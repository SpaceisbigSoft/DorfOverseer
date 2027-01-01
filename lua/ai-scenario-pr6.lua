--@ module = true
-- Art and writing stages on the marked bench copy only.
VERSION_MARK = '0.110.0'

local P = reqscript('ai-scenario-probe-services')
local function items(kind) return df.global.world.items.other[kind] end
local function item_pos(it)
    local x, y, z = dfhack.items.getPosition(it)
    if x ~= nil then return {x = x, y = y, z = z} end
end

local function own(it)
    return it and not (it.flags.trader or it.flags.garbage_collect or it.flags.removed or it.flags.foreign)
end

local function named_hf(id)
    return type(id) == 'number' and id >= 0 and id % 1 == 0 and df.historical_figure.find(id) or nil
end

local function founder(args, site)
    local hf = named_hf(args.founder_id)
    if not hf or type(args.founding_event_id) ~= 'number' then return nil, 'give the founder and founding event IDs from this B checkpoint' end
    local e = df.history_event.find(args.founding_event_id)
    if not e or df.history_event_type[e:getType()] ~= 'CREATE_SITE' or e.site ~= site then
        return nil, 'the named history event does not record creation of this site'
    end
    local who = P.try(function() return e.histfig end) or P.try(function() return e.hfid end)
    if who ~= hf.id then return nil, 'the creation record does not name that historical figure as founder' end
    return hf
end

local function subject(args)
    if args.subject_id ~= nil then
        return named_hf(args.subject_id), 'the requested historical figure does not exist in the loaded world'
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local hf = named_hf(u.hist_figure_id)
        if hf and hf.unit_id == u.id and dfhack.units.isAdult(u) then return hf end
    end
    return nil, 'no adult citizen with a matching historical figure record'
end

local function figure_type(enum)
    -- Read the enum on this build. An unknown name must never be written as another kind of art.
    for _, key in ipairs({'HistFig', 'HistoricalFigure', 'HISTORICAL_FIGURE', 'HISTFIG'}) do
        local n = P.try(function() return enum[key] end)
        if type(n) == 'number' and n >= 0 then return n, key end
    end
end

local function commission(args, dry, _, identity)
    local hf, why
    if args.trial == 'founder' then hf, why = founder(args, identity.site) else hf, why = subject(args) end
    if not hf then return nil, why end
    local kind, token = figure_type(df.job_art_specification.T_type)
    if not token then return nil, 'this DFHack did not expose a historical figure art order type' end
    local order_store = df.global.world.manager_orders
    for _, o in ipairs(order_store.all) do
        if df.job_type[o.job_type] == 'ConstructStatue' then return nil, 'another statue order already stands on this checkpoint' end
    end
    local first = df.global.item_next_id
    if type(first) ~= 'number' or not items('STATUE') then return nil, 'new statue item IDs cannot be read here' end
    local wo = reqscript('workorder')
    local specs = wo.preprocess_orders({{job = 'ConstructStatue', material = 'INORGANIC', amount_total = 1,
                                        art = {type = token, id = hf.id}}})
    wo.fillin_defaults(specs)
    if dry then return {numbers = {subject_id = hf.id}} end
    local id = order_store.manager_order_next_id
    wo.create_orders(specs, true)
    for _, o in ipairs(order_store.all) do
        if o.id == id and df.job_type[o.job_type] == 'ConstructStatue' and o.amount_total == 1
                and o.art_spec.type == kind and o.art_spec.id == hf.id then
            return {first = first, numbers = {subject_id = hf.id, order_id = id}, ids = {founding_event = args.founding_event_id}}
        end
    end
    return nil, 'the one-time statue order did not read back with the exact historical figure'
end

function image_subjects(it)
    local kind = figure_type(df.art_image_element_type)
    local chunk = df.art_image_chunk.find(it.image.id)
    local image = chunk and chunk.images[it.image.subid].art_image
    if not kind or not image then return nil end
    local ids = {}
    for _, el in ipairs(image.elements) do
        if el:getType() == kind then
            local id = P.try(function() return el.histfig end) or P.try(function() return el.hist_figure_id end)
            if type(id) ~= 'number' then return nil end
            ids[#ids + 1] = id
        end
    end
    return ids
end

local function read_commission(run, _, tick, deadline)
    local jobs = P.jobs({ConstructStatue = true}, deadline)
    if not jobs then return end
    local n = run.numbers
    for _, r in ipairs(jobs) do
        if r.job.order_id == n.order_id then
            local shop = dfhack.job.getHolder(r.job)
            if shop then
                run.work = {id = shop.id, seen = tick, position = P.building_pos(shop)}
                n.order_job_id = r.id
            end
        end
    end
    if not run.work or tick <= run.work.seen then return end
    for _, it in ipairs(items('STATUE')) do
        if os.clock() > deadline then return end
        if it.id >= run.first and own(it) and P.near(item_pos(it), run.work.position, 1) then
            local ids = image_subjects(it)
            if ids then
                local exact = false
                for _, id in ipairs(ids) do if id == n.subject_id then exact = true; break end end
                n.statue_id, n.exact_subject = it.id, exact and 1 or 0
                run.ids.shop, run.ids.image, run.ids.subjects = run.work.id, it.image.id, ids
                if exact then return end
            end
        end
    end
end

local function corpse(_, dry, T)
    local r = reqscript('ai-scenario-dangers').stage('bodies', {count = 1}, dry, T)
    if not r.ok then return nil, r.error or 'one temporary body could not be staged' end
    if dry then return {} end
    if not r.bodies or not r.bodies[1] then return nil, 'the temporary death named no unit' end
    return {numbers = {unit_id = r.bodies[1]}}
end

local function move_spot(it, T)
    local p, B = item_pos(it), reqscript('ai-builder')
    if not p then return end
    for _, d in ipairs({{2, 0}, {0, 2}, {-2, 0}, {0, -2}}) do  -- a guess for a short, distinct move
        local q = {x = p.x + d[1], y = p.y + d[2], z = p.z}
        local t = B.tile_info(q.x, q.y, q.z)
        if t and t.shape == 'FLOOR' and not (t.hidden or t.liquid or t.building or t.designated)
                and T.outside(q) == false and P.same_group(p, q, T) then return q end
    end
end

local function read_corpse(run, T, tick, deadline)
    local n = run.numbers
    if not n.death_tick then
        local u = df.unit.find(n.unit_id)
        if not u or not dfhack.units.isDead(u) then return end
        local event = df.incident.find(u.counters.death_id)
        if not event or event.victim ~= u.id or not dfhack.maps.isValidTilePos(u.pos.x, u.pos.y, u.pos.z) then return end
        local at = event.event_year * 403200 + event.event_time
        if at < run.identity.start or at > tick then return end
        n.death_id, n.death_tick = u.counters.death_id, at
        run.ids = {death = P.pos(u.pos)}
    end
    for _, it in ipairs(items('CORPSE') or {}) do
        if os.clock() > deadline then return end
        if it.unit_id == n.unit_id and own(it) and (not n.corpse_id or n.corpse_id == it.id) then
            local pos = item_pos(it)
            if not pos then return end
            if not run.ids.before then
                n.corpse_id, run.ids.before = it.id, pos
            elseif run.moved and tick > run.moved then
                local a = run.ids.before
                n.moved_tiles = math.abs(a.x - pos.x) + math.abs(a.y - pos.y) + math.abs(a.z - pos.z)
                run.ids.after = pos
                return
            elseif not run.moved and not it.flags.in_job and not it.flags.in_inventory and not it.flags.in_building then
                local to = move_spot(it, T)
                if not to then run.void = 'no separate safe floor near the identified corpse'; return end
                if not P.try(dfhack.items.moveToGround, it, xyz2pos(to.x, to.y, to.z)) then
                    run.void = 'the game refused to move the identified corpse'; return
                end
                run.moved = tick
            end
            break
        end
    end
end

local function instrument_subtype(name)
    for i, d in ipairs(df.global.world.raws.itemdefs.instruments) do
        local shown = P.try(dfhack.df2utf, d.name) or d.name
        if shown == name then return i, d end
    end
end

local function instrument(_, dry)
    local act = reqscript('ai-bridge').ACTIONS.order_instrument
    if not act then return nil, 'the bridge has no native instrument order action' end
    local preview = act{amount = 1, dry_run = true}
    if not preview.ok then return nil, preview.error end
    local index, raw = instrument_subtype(preview.instrument)
    if not index or not raw or preview.pieces < 1 then return nil, 'no matching multi-part instrument raw can be read' end
    local first, before = df.global.item_next_id, {}
    if type(first) ~= 'number' or not items('INSTRUMENT') then return nil, 'instrument output item IDs cannot be read' end
    for _, o in ipairs(df.global.world.manager_orders.all) do before[o.id] = true end
    if dry then return {} end
    local reply = act{amount = 1}
    if not reply.ok or reply.instrument ~= preview.instrument then return nil, reply.error or 'the instrument choice changed at staging' end
    local orders = {}
    for _, o in ipairs(df.global.world.manager_orders.all) do
        if not before[o.id] then orders[o.id] = o.reaction_name end
    end
    if not next(orders) then return nil, 'no new instrument orders could be read back' end
    return {orders = orders, first = first, raw = raw.id, parts = preview.pieces, ids = {raw = raw.id}}
end

local function assembly(code, raw, count)
    for _, r in ipairs(df.global.world.raws.reactions.reactions) do
        if r.code == code then
            for _, product in ipairs(r.products) do
                local ok, def = pcall(function()
                    if product.item_type == df.item_type.INSTRUMENT then
                        return df.global.world.raws.itemdefs.instruments[product.item_subtype]
                    end
                end)
                if ok and def and def.id == raw and #r.reagents == count then return r.reagents end
            end
            return false
        end
    end
end

local function read_instrument(run, _, tick, deadline)
    local jobs = P.jobs({CustomReaction = true}, deadline)
    if not jobs then return end
    local n = run.numbers
    for _, r in ipairs(jobs) do
        local code = r.job.reaction_name
        local expected = run.orders[r.job.order_id] and run.orders[r.job.order_id] == code and assembly(code, run.raw, run.parts)
        if expected then
            local seen, slots, part_ids = {}, {}, {}
            for _, ref in ipairs(r.job.items) do
                local it = ref.item
                local index = ref.job_item_idx
                if it and type(index) == 'number' and index >= 0 and index < #expected and not seen[it.id] and not slots[index] then
                    seen[it.id], slots[index] = true, true
                    part_ids[#part_ids + 1] = it.id
                end
            end
            if #part_ids >= run.parts then
                local shop = dfhack.job.getHolder(r.job)
                if shop then
                    run.work = {position = P.building_pos(shop), seen = tick}
                    n.order_id, n.assembly_job_id, n.parts_seen = r.job.order_id, r.id, #part_ids
                    run.ids.parts, run.ids.shop, run.ids.reaction = part_ids, shop.id, code
                end
            end
        end
    end
    if not run.work or tick <= run.work.seen then return end
    for _, it in ipairs(items('INSTRUMENT')) do
        if os.clock() > deadline then return end
        if own(it) and it.id >= run.first and it.subtype.id == run.raw and P.near(item_pos(it), run.work.position, 1) then
            n.instrument_id = it.id
            break
        end
    end
end

function writing(it)
    local refs, out, seen = df.general_ref_type.INTERACTION, {ids = {}, interactions = 0}, {}
    if refs == nil then return nil, 'the interaction ref type could not be read' end
    for _, imp in ipairs(it.improvements) do
        local kind = imp:getType()
        if kind == df.improvement_type.WRITING or kind == df.improvement_type.PAGES then
            for _, id in ipairs(imp.contents) do
                if not seen[id] then
                    local wc = df.written_content.find(id)
                    if not wc or not wc.refs then return nil, 'written content ' .. id .. ' could not be read' end
                    for _, ref in ipairs(wc.refs) do if ref:getType() == refs then out.interactions = out.interactions + 1 end end
                    out.ids[#out.ids + 1], seen[id] = id, true
                end
            end
        end
    end
    if #out.ids == 0 then return nil, 'the item has no readable written content' end
    table.sort(out.ids)
    out.key = table.concat(out.ids, ',')
    return out
end

local function readable(it)
    if not own(it) then return nil end
    local ok, r = pcall(writing, it)
    return ok and r and r.interactions == 0 and r or nil
end

local function library_of(it)
    local b = dfhack.items.getHolderBuilding(it)
    if not b then return end
    local bt = df.building_type[b:getType()]
    if bt ~= 'Bookcase' and bt ~= 'Box' then return end
    for _, l in ipairs(dfhack.world.getCurrentSite().buildings) do
        if df.abstract_building_type[l:getType()] == 'LIBRARY' and not l.flags.DOES_NOT_EXIST then
            for _, id in ipairs(l:getContents().building_ids) do
                local z = df.building.find(id)
                if z and z.spec_sub_flag.active and P.inside(z, P.building_pos(b)) then return l end
            end
        end
    end
end

local function written_items(fn)
    local deadline = os.clock() + 0.18  -- a guess for the stock scan
    for _, kind in ipairs({'BOOK', 'TOOL'}) do
        for _, it in ipairs(items(kind) or {}) do
            if os.clock() > deadline then return nil, 'the written stock could not be read in one slice' end
            if kind == 'BOOK' or it.subtype and (it.subtype.id == 'ITEM_TOOL_QUIRE' or it.subtype.id == 'ITEM_TOOL_SCROLL') then
                local r = readable(it)
                if r then local out = fn(it, r); if out then return out end end
            end
        end
    end
end

local function safe_text(args)
    local out, why = written_items(function(it, r)
        if (args.item_id == nil or args.item_id == it.id) and not it.flags.forbid then
            local lib = library_of(it)
            if lib then
                return {content = r.key, numbers = {item_id = it.id, written_content = r.ids[1], interactions = 0, library_id = lib.id},
                        ids = {written = r.ids}}
            end
        end
    end)
    return out, why or 'no readable interaction-free item shelved in an active library'
end

local function read_text(run)
    local n = run.numbers
    local it = df.item.find(n.item_id)
    local r = it and writing(it)
    if not r or r.key ~= run.content then run.void = 'the same written content could not be read again'; return end
    n.interactions = r.interactions
    if r.interactions > 0 then return end
    for _, loc in ipairs(dfhack.world.getCurrentSite().buildings) do
        if loc.id == n.library_id and loc.scribeinfo then
            for _, job in ipairs(loc.scribeinfo.scribejobs) do
                local id = P.try(function() return job.id end)
                if df.abstract_building_order_type[job.type] == 'COPY_ITEM' and job.target_id == n.item_id and job.unit_id >= 0
                        and type(id) == 'number' and id >= 0 and it.flags.in_job then
                    for _, work in ipairs(r.ids) do
                        if job.relevant_id == work then n.copy_job_id = id; run.ids.copy_worker = job.unit_id; return end
                    end
                end
            end
        end
    end
end

local function duplicate()
    local keep, spare = {}, {}
    local U = reqscript('ai-util')
    local r, why = written_items(function(it, text)
        if not it.flags.forbid and library_of(it) then
            keep[text.key] = keep[text.key] or it.id
        elseif not it.flags.artifact and U.item_free(it) then
            spare[text.key] = spare[text.key] or it.id
        end
        local a, b = keep[text.key], spare[text.key]
        if a and b then
            return {content = text.key, numbers = {retained_item = a, spare_item = b, written_content = text.ids[1], retained_ready = 1},
                    ids = {written = text.ids}}
        end
    end)
    return r, why or 'no two distinct safe items with the same writing and an available spare'
end

local function read_duplicate(run)
    local n = run.numbers
    local a, b = df.item.find(n.retained_item), df.item.find(n.spare_item)
    local old, spare = readable(a), readable(b)
    if not old or not spare or old.key ~= run.content or spare.key ~= run.content then
        run.void = 'the retained and spare copies could not both be read again'; return
    end
    n.retained_ready = library_of(a) and not a.flags.forbid and 1 or 0
    if b.flags.artifact then run.void = 'the spare reading is for an artifact'; return end
    local goods = reqscript('ai-trade').GOODS or {}
    local kind = df.item_type[b:getType()]
    for _, k in ipairs(goods) do if k == kind then run.ids.catalogue_kind = kind; return end end
    run.void = 'the native trade catalogue has no sale eligibility check for this written item type'
end

local function vault(zid, did)
    local z, d = df.building.find(zid), df.building.find(did)
    if not z or not d or df.building_type[d:getType()] ~= 'Door' or d.z ~= z.z or not d.door_flags.forbidden then return end
    local x, y = d.centerx, d.centery
    local on_edge = (x == z.x1 - 1 or x == z.x2 + 1) and y >= z.y1 and y <= z.y2
                 or (y == z.y1 - 1 or y == z.y2 + 1) and x >= z.x1 and x <= z.x2
    if not on_edge then return end
    for _, r in ipairs(reqscript('ai-artifacts').ai_rooms()) do
        if r.zone_id == zid and r.secure and r.doors == 1 and r.outside == false and not r.unread and r.visitors == false then
            return z
        end
    end
end

local function secret_slab(args)
    local zid, did = math.tointeger(args.vault_zone), math.tointeger(args.vault_door)
    if not zid or not did or not vault(zid, did) then return nil, 'no named private vault with one locked entrance was verified' end
    local kind = df.slab_engraving_type.Secrets
    if kind == nil then return nil, 'the native Secrets slab engraving type could not be read' end
    for _, it in ipairs(items('SLAB') or {}) do
        if own(it) and it.engraving_type == kind and (args.item_id == nil or args.item_id == it.id) then
            return {numbers = {slab_id = it.id, vault_zone = zid, vault_door = did}, ids = {before = item_pos(it)}}
        end
    end
    return nil, 'no native Secrets slab on the checkpoint'
end

local function read_slab(run, T)
    local n = run.numbers
    local z, it = vault(n.vault_zone, n.vault_door), df.item.find(n.slab_id)
    if not z or not it or it.engraving_type ~= df.slab_engraving_type.Secrets then
        run.void = 'the private vault or the original Secrets slab could no longer be read'; return
    end
    local b = dfhack.items.getHolderBuilding(it)
    local p = b and P.building_pos(b)
    local here = p and T.group(p)
    if p then run.ids.holder, run.ids.after, run.ids.group = b.id, p, here end
    if type(here) == 'number' and here > 0 and here ~= T.interior_group() and P.inside(z, p)
            and df.building_type[b:getType()] == 'Box' and not it.flags.in_job and not it.flags.in_inventory then
        n.custody = 1
    end
end

CASES = {
    founder = {prepare = commission, read = read_commission}, subject = {prepare = commission, read = read_commission},
    corpse = {prepare = corpse, read = read_corpse}, instrument = {prepare = instrument, read = read_instrument},
    secret_slab = {prepare = secret_slab, read = read_slab}, safe_text = {prepare = safe_text, read = read_text},
    duplicate = {prepare = duplicate, read = read_duplicate},
}
