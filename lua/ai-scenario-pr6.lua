--@ module = true
-- Art and writing stages on the marked bench copy only.
VERSION_MARK = '0.110.0'

local P = reqscript('ai-scenario-probe-services')
local function items(kind) return df.global.world.items.other[kind] end
local function item_pos(it)
    local x, y, z = dfhack.items.getPosition(it)
    if x ~= nil then return {x = x, y = y, z = z} end
end

local function own(it, allow_imported)
    return it and not (it.flags.trader or it.flags.garbage_collect or it.flags.removed or it.flags.foreign and not allow_imported)
end

local function named_hf(id)
    return type(id) == 'number' and id >= 0 and id % 1 == 0 and df.historical_figure.find(id) or nil
end

local function founder(args, site)
    local hf = named_hf(args.founder_id)
    if not hf or type(args.founding_event_id) ~= 'number' then return nil, 'give the founder and founding event IDs from this B checkpoint' end
    local e = df.history_event.find(args.founding_event_id)
    if not e or df.history_event_type[e:getType()] ~= 'CREATED_SITE' or e.site ~= site then
        return nil, 'the named history event does not record creation of this site'
    end
    if e.builder_hf ~= hf.id then return nil, 'the creation record does not name that historical figure as founder' end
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

local COMPLETION = 'ai-scenario-pr6/commission'
local COMMISSION_TICKS = 56 * 1200

local function watch_commission(eventful, run, identity, kind)
    function run.stop() eventful.onJobCompleted[COMPLETION] = nil end
    eventful.onJobCompleted[COMPLETION] = function(job)
        local now = P.now()
        if P.RUN ~= run or not dfhack.isMapLoaded() or df.global.plotinfo.site_id ~= identity.site
                or df.global.world.cur_savegame.save_dir ~= identity.load or now < identity.start
                or now - identity.start > COMMISSION_TICKS then
            run.stop()
            return
        end
        local ok = pcall(function()
            if df.job_type[job.job_type] ~= 'ConstructStatue' then return end
            if job.order_id ~= run.numbers.order_id then
                if not run.work or now <= run.work.at then run.void = 'another statue job completed during the commission' end
                return
            end
            local shop, worker = dfhack.job.getHolder(job), dfhack.job.getWorker(job)
            local after = df.global.item_next_id
            if not (shop and worker and worker.hist_figure_id >= 0 and job.art_spec.type == kind
                    and job.art_spec.id == run.numbers.subject_id and type(after) == 'number') then
                run.void = 'the completed statue job did not verify its workshop, worker and commissioned subject'
                return
            end
            run.work = {job = job.id, shop = shop.id, position = P.building_pos(shop), maker = worker.hist_figure_id,
                        at = now, after = after}
        end)
        if not ok then run.void = 'the native statue job completion could not be read' end
        if run.void then run.stop() end
    end
end

local function commission(args, dry, _, identity)
    local hf, why
    if args.trial == 'founder' then hf, why = founder(args, identity.site) else hf, why = subject(args) end
    if not hf then return nil, why end
    local token = 'HistoricalFigure'
    local kind = df.job_art_specifier_type[token]
    if type(kind) ~= 'number' or kind < 0 then return nil, 'this DFHack did not expose a historical figure art order type' end
    local order_store = df.global.world.manager_orders
    for _, o in ipairs(order_store.all) do
        if df.job_type[o.job_type] == 'ConstructStatue' then return nil, 'another statue order already stands on this checkpoint' end
    end
    local first = df.global.item_next_id
    if type(first) ~= 'number' or not items('STATUE') then return nil, 'new statue item IDs cannot be read here' end
    local wo = reqscript('workorder')
    local eventful = P.try(require, 'plugins.eventful')
    if not eventful or not eventful.onJobCompleted or not eventful.eventType.JOB_COMPLETED then
        return nil, 'the native job completion event is unavailable'
    end
    local specs = wo.preprocess_orders({{job = 'ConstructStatue', material = 'INORGANIC', amount_total = 1,
                                        art = {type = token, id = hf.id}}})
    wo.fillin_defaults(specs)
    if dry then return {numbers = {subject_id = hf.id}} end
    if not pcall(eventful.enableEvent, eventful.eventType.JOB_COMPLETED, 0) then
        return nil, 'the native job completion event could not be enabled'
    end
    local id = order_store.manager_order_next_id
    wo.create_orders(specs, true)
    for _, o in ipairs(order_store.all) do
        if o.id == id and df.job_type[o.job_type] == 'ConstructStatue' and o.amount_total == 1
                and o.art_spec.type == kind and o.art_spec.id == hf.id then
            local run = {first = first, numbers = {subject_id = hf.id, order_id = id}, ids = {founding_event = args.founding_event_id}}
            watch_commission(eventful, run, identity, kind)
            return run
        end
    end
    return nil, 'the one-time statue order did not read back with the exact historical figure'
end

function image_subjects(it)
    local kind = df.art_image_element_type.CREATURE
    local chunk = df.art_image_chunk.find(it.image.id)
    local member = chunk and P.try(function() return chunk.images[it.image.subid] end)
    local image = member and member.art_image
    if not kind or not image then return nil end
    local ids = {}
    for _, el in ipairs(image.elements) do
        if el:getType() == kind then
            local id = el.histfig
            if type(id) ~= 'number' then return nil end
            if id >= 0 then ids[#ids + 1] = id end
        end
    end
    return ids
end

local function read_commission(run, _, tick, deadline)
    if run.void then return false, run.void end
    local n, work = run.numbers, run.work
    if n.statue_id then return true end
    if not work and tick - run.identity.start > COMMISSION_TICKS then
        run.stop()
        return false, 'the commission did not complete within the trial'
    end
    if not work or tick <= work.at then return true end
    local stock = items('STATUE')
    if not stock then return false, 'new statue items could not be read' end
    local statue
    for _, it in ipairs(stock) do
        if os.clock() > deadline then return false, 'new statue items could not all be checked in this slice' end
        if it.id >= run.first and it.id < work.after and it.maker == work.maker and own(it) then
            local pos = item_pos(it)
            if not pos then return false, 'a statue from the commissioned maker has an unreadable position' end
            if P.near(pos, work.position, 1) then
                if statue then
                    run.stop()
                    run.void = 'more than one statue matches the maker and workshop of the completed job'
                    return false, run.void
                end
                statue = it
            end
        end
    end
    if not statue then return false, 'the completed statue job has no attributable output at its workshop' end
    local ids = image_subjects(statue)
    if not ids then return false, 'the commissioned statue image could not be read' end
    local exact = false
    for _, id in ipairs(ids) do if id == n.subject_id then exact = true; break end end
    n.order_job_id, n.completion_tick = work.job, work.at
    n.statue_id, n.exact_subject = statue.id, exact and 1 or 0
    run.ids.shop, run.ids.maker, run.ids.image, run.ids.subjects = work.shop, work.maker, statue.image.id, ids
    run.stop()
    return true
end

local function same_pos(a, b)
    return a and b and a.x == b.x and a.y == b.y and a.z == b.z
end

local function death_record(u, identity, now)
    local event = df.incident.find(u.counters.death_id)
    if not event or event.type ~= df.incident_type.Death or event.victim ~= u.id or event.site ~= identity.site then return end
    local at = event.event_year * 403200 + event.event_time
    if at < identity.start or at > now then return end
    local x, y, z = event.world_x, event.world_y, event.world_z
    local world = type(x) == 'number' and x >= 0 and type(y) == 'number' and y >= 0
        and type(z) == 'number' and z ~= -1 and {x = x, y = y, z = z} or nil
    return {id = u.counters.death_id, at = at, world = world}
end

local function own_corpse_move(run, identity)
    -- Sampler drafts can be discarded after the game already moved the item.
    -- Keep this one intent with the staged run, outside the copied sample.
    local receipt
    function run.move_receipt() return receipt end
    function run.move_once(it, dest, tick)
        if receipt then return receipt end
        if P.RUN ~= run or run.void or not dfhack.isMapLoaded() or df.global.plotinfo.site_id ~= identity.site
                or df.global.world.cur_savegame.save_dir ~= identity.load or P.now() ~= tick then return end
        if it.id ~= run.numbers.corpse_id or it.unit_id ~= run.numbers.unit_id or not same_pos(item_pos(it), run.ids.before) then return end
        receipt = {item = it.id, destination = dest, tick = tick}
        local ok, moved = pcall(dfhack.items.moveToGround, it, xyz2pos(dest.x, dest.y, dest.z))
        receipt.reached = ok and moved == true and same_pos(item_pos(it), dest)
        return receipt
    end
end

local function corpse(_, dry, T, identity)
    local r = reqscript('ai-scenario-dangers').stage('bodies', {count = 1}, dry, T)
    if not r.ok then return nil, r.error or 'one temporary body could not be staged' end
    if dry then return {} end
    if not r.bodies or not r.bodies[1] then return nil, 'the temporary death named no unit' end
    local id = r.bodies[1]
    local run = {numbers = {unit_id = id}, ids = {}}
    local u = df.unit.find(id)
    local at = P.now()
    local death = u and dfhack.units.isDead(u) and death_record(u, identity, at)
    if death then
        run.numbers.death_id, run.numbers.death_tick, run.ids.death_world = death.id, death.at, death.world
        if death.at == at and dfhack.maps.isValidTilePos(u.pos.x, u.pos.y, u.pos.z) then run.ids.death = P.pos(u.pos) end
    end
    own_corpse_move(run, identity)
    return run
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
    local receipt = run.move_receipt()
    if receipt then
        local to = receipt.destination
        run.ids.destination = to
        if not receipt.reached then
            run.void = 'the one native move did not verify the intended corpse destination'
            return false, run.void
        end
        if tick <= receipt.tick then return true end
        local it = df.item.find(receipt.item)
        if not own(it) or it.unit_id ~= n.unit_id or not it.flags.on_ground then return false, 'the moved corpse could not be read on the floor' end
        local pos = item_pos(it)
        if not pos then return false, 'the moved corpse has no readable position' end
        if not same_pos(pos, to) then
            run.void = 'the same corpse was no longer at its intended destination'
            return false, run.void
        end
        local from = run.ids.before
        n.moved_tiles = math.abs(from.x - to.x) + math.abs(from.y - to.y) + math.abs(from.z - to.z)
        run.ids.after = pos
        return true
    end
    if not n.death_tick then
        local u = df.unit.find(n.unit_id)
        if not u then return false, 'the staged unit could not be read' end
        if not dfhack.units.isDead(u) then return true end
        local death = death_record(u, run.identity, tick)
        if not death then return false, 'the death incident could not be tied to this victim and marked site' end
        n.death_id, n.death_tick, run.ids.death_world = death.id, death.at, death.world
    end
    if not run.ids.death and not run.ids.death_world then return false, 'no verified initial coordinate for the death incident' end
    local corpses = items('CORPSE')
    if not corpses then return false, 'the corpse list could not be read' end
    for _, it in ipairs(corpses) do
        if os.clock() > deadline then return false, 'the corpse search exceeded this slice' end
        if it.unit_id == n.unit_id and own(it) and (not n.corpse_id or n.corpse_id == it.id) then
            local pos = item_pos(it)
            if not pos then return false, 'the identified corpse has no readable position' end
            if not run.ids.before then
                n.corpse_id, run.ids.before = it.id, pos
            elseif not same_pos(pos, run.ids.before) then
                run.void = 'the corpse moved from its baseline before the intended move'
                return false, run.void
            elseif it.flags.on_ground and not it.flags.in_job and not it.flags.in_inventory and not it.flags.in_building then
                local to = move_spot(it, T)
                if not to then run.void = 'no separate safe floor near the identified corpse'; return false, run.void end
                if os.clock() > deadline then return false, 'the corpse move preparation exceeded this slice' end
                if not run.move_once(it, to, tick) then return false, 'the marked copy or corpse baseline changed before the move' end
            end
            break
        end
    end
    return true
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
    local before = {}
    for _, o in ipairs(df.global.world.manager_orders.all) do before[o.id] = true end
    if dry then return {} end
    local reply = act{amount = 1}
    if not reply.ok or reply.instrument ~= preview.instrument then return nil, reply.error or 'the instrument choice changed at staging' end
    local orders = {}
    for _, o in ipairs(df.global.world.manager_orders.all) do
        if not before[o.id] then orders[o.id] = o.reaction_name end
    end
    if not next(orders) then return nil, 'no new instrument orders could be read back' end
    return {orders = orders, raw = raw.id, parts = preview.pieces, ids = {raw = raw.id}}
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

local function assembly_parts(job, expected, deadline)
    local seen, quantities, part_ids = {}, {}, {}
    for _, ref in ipairs(job.items) do
        if os.clock() > deadline then return nil, 'the assembly items exceeded this read slice' end
        local it, i = ref.item, ref.job_item_idx
        local raw = type(i) == 'number' and i >= 0 and i < #expected and expected[i] or nil
        if it and raw and ref.role == df.job_role_type.Reagent and not seen[it.id]
                and raw:getType() == df.reaction_reagent_type.item and not raw.flags.PRESERVE_REAGENT and not raw.flags.IN_CONTAINER
                and raw.item_type >= 0 and raw.item_subtype >= 0 and it:getType() == raw.item_type and it:getSubtype() == raw.item_subtype then
            quantities[i] = (quantities[i] or 0) + it:getStackSize()
            seen[it.id] = true
            part_ids[#part_ids + 1] = it.id
        end
    end
    for i = 0, #expected - 1 do
        if (quantities[i] or 0) == 0 or quantities[i] ~= expected[i].quantity then return end
    end
    return part_ids
end

local function read_instrument(run, _, _, deadline)
    local jobs = P.jobs({CustomReaction = true}, deadline)
    if not jobs then return false, 'the assembly jobs did not fit in this read slice' end
    local n = run.numbers
    for _, r in ipairs(jobs) do
        local code = r.job.reaction_name
        local expected = run.orders[r.job.order_id] and run.orders[r.job.order_id] == code and assembly(code, run.raw, run.parts)
        if expected then
            local part_ids, unread = assembly_parts(r.job, expected, deadline)
            if unread then return false, unread end
            if part_ids then
                local shop = dfhack.job.getHolder(r.job)
                if shop then
                    n.order_id, n.assembly_job_id, n.parts_seen = r.job.order_id, r.id, #part_ids
                    run.ids.parts, run.ids.shop, run.ids.reaction = part_ids, shop.id, code
                end
            end
        end
    end
    run.unavailable = n.parts_seen and 'the exact assembly completion, consumed parts and resulting instrument were not linked'
        or 'no order-linked assembly with every required native part and quantity was read'
    return true
end

function writing(it, deadline)
    local refs, out, seen = df.general_ref_type.INTERACTION, {ids = {}, interactions = 0}, {}
    if refs == nil then return nil, 'the interaction ref type could not be read' end
    for _, imp in ipairs(it.improvements) do
        if deadline and os.clock() > deadline then return nil, 'written references exceeded this read slice' end
        local kind = imp:getType()
        if kind == df.improvement_type.WRITING or kind == df.improvement_type.PAGES then
            for _, id in ipairs(imp.contents) do
                if deadline and os.clock() > deadline then return nil, 'written references exceeded this read slice' end
                if not seen[id] then
                    local wc = df.written_content.find(id)
                    if not wc or not wc.refs then return nil, 'written content ' .. id .. ' could not be read' end
                    for _, ref in ipairs(wc.refs) do
                        if deadline and os.clock() > deadline then return nil, 'written references exceeded this read slice' end
                        if ref:getType() == refs then out.interactions = out.interactions + 1 end
                    end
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

local function readable(it, allow_imported)
    if not own(it, allow_imported) then return nil end
    local ok, r = pcall(writing, it)
    return ok and r and r.interactions == 0 and r or nil
end

local function is_library(loc)
    return df.abstract_building_type[loc:getType()] == 'LIBRARY' and not loc.flags.DOES_NOT_EXIST
end

local function active_zone(id)
    local z = df.building.find(id)
    return z and z.spec_sub_flag.active and z or nil
end

local function library_of(it)
    local b = dfhack.items.getHolderBuilding(it)
    if not b then return end
    local bt = df.building_type[b:getType()]
    if bt ~= 'Bookcase' and bt ~= 'Box' then return end
    for _, l in ipairs(dfhack.world.getCurrentSite().buildings) do
        if is_library(l) then
            for _, id in ipairs(l:getContents().building_ids) do
                if P.inside(active_zone(id), P.building_pos(b)) then return l end
            end
        end
    end
end

local function written_items(fn, allow_imported)
    local deadline = os.clock() + 0.18  -- a guess for the stock scan
    for _, kind in ipairs({'BOOK', 'TOOL'}) do
        for _, it in ipairs(items(kind) or {}) do
            if os.clock() > deadline then return nil, 'the written stock could not be read in one slice' end
            if kind == 'BOOK' or it.subtype and (it.subtype.id == 'ITEM_TOOL_QUIRE' or it.subtype.id == 'ITEM_TOOL_SCROLL') then
                local r = readable(it, allow_imported)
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
    end, true)
    return out, why or 'no readable interaction-free item shelved in an active library'
end

local function live_copy(job, loc, site, deadline)
    local worker = df.unit.find(job.unit_id)
    if not worker or dfhack.units.isDead(worker) then return end
    local activity = df.activity_entry.find(job.activity_entry_id)
    for _, event in ipairs(activity and activity.events or {}) do
        if os.clock() > deadline then return nil, 'the copy activity exceeded this read slice' end
        if event.event_id == job.activity_event_id and df.activity_event_type[event:getType()] == 'CopyWrittenContent'
                and not event.flags.dismissed and event.site_id == site and event.location_id == loc.id
                and event.ab_order_id == job.id and event.unit_id == worker.id then return event.event_id end
    end
end

local function read_text(run, _, tick, deadline)
    local n = run.numbers
    n.copy_job_id, run.ids.copy_worker, run.ids.copy_activity = nil, nil, nil
    n.interactions = run.unsafe_interactions
    if n.interactions then return true end
    local it = df.item.find(n.item_id)
    if not own(it, true) then return false, 'the original written item could not be read in fort custody' end
    local r, why = writing(it, deadline)
    if not r then return false, why end
    n.interactions = r.interactions
    if r.interactions > 0 then
        run.unsafe_interactions, run.ids.unsafe_at = r.interactions, tick
        return true
    end
    if r.key ~= run.content then
        run.void = 'the original written item now contains a different work'
        return false, run.void
    end
    if it.flags.forbid or not it.flags.in_job then return true end
    local site = dfhack.world.getCurrentSite()
    if not site then return false, 'the library site could not be read' end
    for _, loc in ipairs(site.buildings) do
        if os.clock() > deadline then return false, 'the library search exceeded this slice' end
        if loc.id == n.library_id and is_library(loc) and loc.scribeinfo then
            local open = false
            for _, id in ipairs(loc:getContents().building_ids) do if active_zone(id) then open = true; break end end
            if not open then return true end
            for _, job in ipairs(loc.scribeinfo.scribejobs) do
                if os.clock() > deadline then return false, 'the copy orders did not fit in this read slice' end
                if df.abstract_building_order_type[job.type] == 'COPY_ITEM' and job.target_id == n.item_id and job.unit_id >= 0
                        and job.id >= 0 then
                    for _, work in ipairs(r.ids) do
                        if job.relevant_id == work then
                            local event, unread = live_copy(job, loc, run.identity.site, deadline)
                            if unread then return false, unread end
                            if event then
                                n.copy_job_id, n.written_content = job.id, work
                                run.ids.copy_worker = job.unit_id
                                run.ids.copy_activity = {entry = job.activity_entry_id, event = event}
                                return true
                            end
                        end
                    end
                end
            end
        end
    end
    return true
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
        run.void = 'the retained and spare copies could not both be read again'; return false, run.void
    end
    n.retained_ready = library_of(a) and not a.flags.forbid and 1 or 0
    run.void = b.flags.artifact and 'the spare reading is for an artifact'
        or 'item-level native sale eligibility for this written item and caravan is unproved'
    return false, run.void
end

local function vault(zid, did)
    local z, d = df.building.find(zid), df.building.find(did)
    if not z or not d or df.building_type[d:getType()] ~= 'Door' or d.z ~= z.z or not d.door_flags.forbidden
            or d:getBuildStage() < d:getMaxBuildStage() then return end
    local x, y = d.centerx, d.centery
    local on_edge = (x == z.x1 - 1 or x == z.x2 + 1) and y >= z.y1 and y <= z.y2
                 or (y == z.y1 - 1 or y == z.y2 + 1) and x >= z.x1 and x <= z.x2
    if not on_edge then return end
    for _, r in ipairs(reqscript('ai-artifacts').ai_rooms()) do
        if r.zone_id == zid and r.secure and r.doors == 1 and r.outside == false and not r.unread and r.visitors == false then
            return z, d
        end
    end
end

local function vault_chest(id, z)
    local b = df.building.find(id)
    if b and df.building_type[b:getType()] == 'Box' and b:getBuildStage() >= b:getMaxBuildStage()
            and P.inside(z, P.building_pos(b)) then return b end
end

local function chest_holds(chest, it, holder, deadline)
    if not holder or holder.id ~= chest.id then return false end
    local role = df.building_item_role_type
    for _, entry in ipairs(chest.contained_items) do
        if os.clock() > deadline then return nil, 'the chest contents exceeded this read slice' end
        if entry.item and entry.item.id == it.id and (entry.use_mode == role.TEMP or entry.use_mode == role.TEMP_PRINTHIDDEN) then
            return true
        end
    end
    return false
end

local function isolated_vault(z, door, chest, T, deadline)
    local x, y = door.centerx, door.centery
    if not door.door_flags.closed or not door.door_flags.forbidden then return nil, 'the nominated vault door is open or unlocked' end
    local at = dfhack.buildings.findAtTile(xyz2pos(x, y, z.z))
    if not at or at.id ~= door.id then return nil, 'the nominated door does not occupy the vault entrance' end
    local dx = x < z.x1 and 1 or x > z.x2 and -1 or 0
    local dy = y < z.y1 and 1 or y > z.y2 and -1 or 0
    local inside, outside = {x=x+dx, y=y+dy, z=z.z}, {x=x-dx, y=y-dy, z=z.z}
    local public, private = T.interior_group(), T.group(P.building_pos(chest))
    if type(public) ~= 'number' or public <= 0 or type(private) ~= 'number' or private <= 0 or public == private
            or not P.inside(z, inside) or T.group(inside) ~= private or T.group(outside) ~= public then
        return nil, 'the door could not be shown to separate the vault from the fort passage'
    end
    local B = reqscript('ai-builder')
    local function shape(xx, yy, level)
        local t = B.tile_info(xx, yy, level)
        return t and t.hidden == false and not t.liquid and t.shape or nil
    end
    for yy = z.y1 - 1, z.y2 + 1 do
        for xx = z.x1 - 1, z.x2 + 1 do
            if os.clock() > deadline then return nil, 'the vault boundary exceeded this read slice' end
            if xx < z.x1 or xx > z.x2 or yy < z.y1 or yy > z.y2 then
                if (xx ~= x or yy ~= y) and shape(xx, yy, z.z) ~= 'WALL' then
                    return nil, 'another horizontal vault entrance could not be ruled out'
                end
            else
                for level = z.z - 1, z.z + 1 do
                    local s = shape(xx, yy, level)
                    if s ~= 'FLOOR' and s ~= 'WALL' then return nil, 'another level may give access to the vault' end
                end
            end
        end
    end
    return true
end

local function secret_slab(args)
    local zid, did, cid = math.tointeger(args.vault_zone), math.tointeger(args.vault_door), math.tointeger(args.vault_chest)
    local z = zid and did and vault(zid, did)
    if not z then return nil, 'no named private vault with one locked entrance was verified' end
    local chest = cid and vault_chest(cid, z)
    if not chest then return nil, 'give the exact vault chest ID for this checkpoint' end
    local kind = df.slab_engraving_type.Secrets
    if kind == nil then return nil, 'the native Secrets slab engraving type could not be read' end
    local deadline = os.clock() + 0.18
    for _, it in ipairs(items('SLAB') or {}) do
        if os.clock() > deadline then return nil, 'the Secrets slab search exceeded this read slice' end
        if own(it) and it.engraving_type == kind and (args.item_id == nil or args.item_id == it.id) then
            local holder, before = dfhack.items.getHolderBuilding(it), item_pos(it)
            if holder and holder.id == cid then return nil, 'the slab is already held by the designated chest' end
            if not before then return nil, 'the original slab position could not be read' end
            return {numbers = {slab_id = it.id, vault_zone = zid, vault_door = did, vault_chest = cid},
                    ids = {before = before, before_holder = holder and holder.id}}
        end
    end
    return nil, 'no native Secrets slab on the checkpoint'
end

local function read_slab(run, T, _, deadline)
    local n = run.numbers
    n.custody = nil
    run.ids.holder, run.ids.after, run.ids.group = nil, nil, nil
    local z, door = vault(n.vault_zone, n.vault_door)
    local it, chest = df.item.find(n.slab_id), z and vault_chest(n.vault_chest, z)
    if not chest or not own(it) or it.engraving_type ~= df.slab_engraving_type.Secrets then
        return false, 'the designated private vault, chest or original Secrets slab could no longer be read'
    end
    local holder = dfhack.items.getHolderBuilding(it)
    local stored, unread = chest_holds(chest, it, holder, deadline)
    if unread then return false, unread end
    if run.ids.before_holder == chest.id or not stored or it.flags.in_job or it.flags.in_inventory then
        run.unavailable = 'the original slab was not observed transferring into the designated chest'
        return true
    end
    local safe, why = isolated_vault(z, door, chest, T, deadline)
    run.unavailable = why
    if not safe then return true end
    local p = P.building_pos(chest)
    run.ids.holder, run.ids.after, run.ids.group = chest.id, p, T.group(p)
    n.custody = 1
    return true
end

CASES = {
    founder = {prepare = commission, read = read_commission}, subject = {prepare = commission, read = read_commission},
    corpse = {prepare = corpse, read = read_corpse}, instrument = {prepare = instrument, read = read_instrument},
    secret_slab = {prepare = secret_slab, read = read_slab}, safe_text = {prepare = safe_text, read = read_text},
    duplicate = {prepare = duplicate, read = read_duplicate},
}
