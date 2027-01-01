--@module = true
VERSION_MARK = '0.110.0'

local RUN
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-scenario-p4-ban'] = function(sc)
        if (sc == SC_MAP_UNLOADED or sc == SC_MAP_LOADED) and RUN and RUN.args.trial == 'p4_ban' then RUN = nil end
    end
end

local function B() return reqscript('ai-builder') end
local function D() return reqscript('ai-feat-depot') end
local function G() return reqscript('ai-gates') end
local function id(v) return type(v) == 'number' and v >= 0 and math.tointeger(v) or nil end
local function tick() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function point(p)
    if p and id(p.x) and id(p.y) and id(p.z) then return {x = p.x, y = p.y, z = p.z} end
end
local function inside(p, b)
    return p and b and p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 or false
end
local function close(p, q)
    return p and q and p.z == q.z and math.abs(p.x - q.x) + math.abs(p.y - q.y) <= 1 or false
end
local function group(p) return p and B().walk_group(p.x, p.y, p.z) end
local function built(n, kind)
    local b = n and df.building.find(n)
    if b and df.building_type[b:getType()] == kind and b:getBuildStage() >= b:getMaxBuildStage() then return b end
end
local function lord(a) return a.civ or df.global.plotinfo.civ_id end
local function artifact(item) return item and item.flags.artifact == true end

local function args_of(a)
    local o = {trial = a.trial, force = a.force ~= false}
    for _, k in ipairs({'depot', 'old_depot', 'bridge', 'civ', 'unit', 'bin', 'legal', 'banned', 'taboo', 'item', 'display'}) do o[k] = id(a[k]) end
    for _, k in ipairs({'home', 'approach', 'shelter'}) do o[k] = point(a[k]) end
    return o
end

local function caravan(civ)
    for _, c in ipairs(df.global.plotinfo.caravans) do
        local s = df.caravan_state.T_trade_state[c.trade_state]
        if c.entity == civ and s ~= nil and s ~= 'None' and c.time_remaining > 0 then return c end
    end
end

local function bridge(a)
    local b = built(a.bridge, 'Bridge')
    if not b then return nil end
    local f = b.gate_flags
    if type(f.raised) ~= 'boolean' or type(f.raising) ~= 'boolean' or type(f.lowering) ~= 'boolean' then return nil end
    return b, f.raised and not f.lowering, not (f.raised or f.raising or f.lowering)
end

local function held_goods(u)
    local ids = {}
    for _, inv in ipairs(u.inventory) do
        if inv.mode == df.inv_item_role_type.Hauled and inv.item and inv.item.flags.trader == true then ids[#ids + 1] = inv.item.id end
    end
    return ids
end

local function merchant(u, depot, span, mw, mh)
    local raw = df.creature_raw.find(u.race)
    if not raw then error('a merchant creature raw is unreadable') end
    local kind = raw.creature_id:find('WAGON$') and 'wagon' or nil
    local mount = u.relationship_ids[df.unit_relationship_type.RiderMount]
    if not kind and dfhack.units.isAnimal(u) and type(mount) == 'number' and mount < 0 then kind = 'pack' end
    if not kind then return nil end
    local p, dead = point(u.pos), dfhack.units.isDead(u)
    local left = u.flags1.left
    if type(left) ~= 'boolean' then error('native merchant departure flag is unreadable') end
    local cargo = kind == 'pack' and held_goods(u) or nil
    return {id = u.id, civ = u.civ_id, kind = kind, position = p, left = left, dead = dead,
        edge = p and math.min(p.x, p.y, mw - 1 - p.x, mh - 1 - p.y) <= 1 or false,
        depot = inside(p, depot), on_bridge = inside(p, span), cargo = cargo and #cargo, cargo_ids = cargo}
end

local READ = {}

local function trip(a, tracked)
    local depot = built(a.depot, 'TradeDepot')
    local span, _, down = bridge(a)
    if not depot or a.trial == 'p4_refit' and not span then return nil, 'the trial depot or its lowered bridge cannot be read' end
    local mw, mh = B().map_size()
    local rows, seen, wagons, civ = {}, {}, 0, lord(a)
    local present = false
    local function add(u)
        if seen[u.id] then return end
        seen[u.id] = true
        local r = merchant(u, depot, span, mw, mh)
        if not r then return end
        if r.kind == 'wagon' and r.civ == civ and not (r.left or r.dead) then wagons = wagons + 1 end
        if #rows >= 64 then error('too many wagon or pack rows to follow this visit') end   -- a guess
        rows[#rows + 1], tracked[u.id] = r, true
    end
    for i, u in ipairs(df.global.world.units.active) do
        if i > 20000 then return nil, 'the merchant unit read went past its bound' end   -- a guess
        if u.flags1.merchant and (not u.flags1.inactive or tracked[u.id]) then
            if u.civ_id == civ and not (u.flags1.left or dfhack.units.isDead(u)) then present = true end
            add(u)
        end
    end
    for n in pairs(tracked) do
        local u = not seen[n] and df.unit.find(n)
        if u then add(u) end
    end
    local count = id(depot.times_wagon_completed_dropoff)
    if not count and a.trial ~= 'p4_pack' then return nil, 'the native depot unload counter cannot be read' end
    local old = a.old_depot and df.building.find(a.old_depot)
    table.sort(rows, function(left, right) return left.id < right.id end)
    return {depot_id = depot.id, civ = civ, unloaded = count, wagons = wagons, traffic = rows, old_id = a.old_depot,
        caravan_active = present or caravan(civ) ~= nil,
        old_present = old and df.building_type[old:getType()] == 'TradeDepot' or false,
        old_built = old and old:getBuildStage() >= old:getMaxBuildStage() or false, bridge_id = a.bridge, bridge_down = down}
end
READ.p4_wagon, READ.p4_pack, READ.p4_refit = trip, trip, trip

local function sale(item)
    local owner
    if not item or type(item.flags.trader) ~= 'boolean' then error('the sale item is unreadable') end
    for _, r in ipairs(item.general_refs) do
        if r:getType() == df.general_ref_type.ENTITY_ITEMOWNER then owner = id(r.entity_id) end
    end
    return item.flags.trader, owner
end

local function in_bin(bin, a, b)
    local one, two = false, false
    for _, it in ipairs(dfhack.items.getContainedItems(bin)) do
        if it.id == a then one = true end
        if it.id == b then two = true end
    end
    return one, two
end

local function bin_at_depot(bin, depot)
    if not depot then return false end
    for _, entry in ipairs(depot.contained_items) do
        if entry.use_mode == df.building_item_role_type.TEMP and entry.item == bin then return true end
    end
    return false
end

function READ.p4_ban(a, tracked)
    local bin, sold, held = df.item.find(a.bin or -1), df.item.find(a.legal or -1), df.item.find(a.banned or -1)
    if not (bin and sold and held and a.legal ~= a.banned and bin:getType() == df.item_type.BIN)
            or artifact(bin) or artifact(sold) or artifact(held) then
        return nil, 'name a bin and two distinct non-artifact children to follow'
    end
    local one, two = in_bin(bin, a.legal, a.banned)
    local lib = reqscript('ai-bans')
    local bans = lib.sale_bans()
    if not bans then return nil, 'export mandates could not be read' end
    local legal, restricted = lib.sale_key(sold), lib.sale_key(held)
    if not legal or not restricted then return nil, 'a child item type or material could not be read' end
    local own, owner = sale(sold)
    local civ = lord(a)
    local visit = caravan(civ)
    if visit and not tracked.visit then tracked.visit = visit end
    local at_depot = visit ~= nil and visit == tracked.visit and visit.trade_state == df.caravan_state.T_trade_state.AtDepot
    return {bin_id = bin.id, legal_id = sold.id, banned_id = held.id, civ = civ, depot_id = a.depot,
        bin_at_depot = bin_at_depot(bin, built(a.depot, 'TradeDepot')), same_visit = at_depot,
        press = tracked.press, legal_inside = one, banned_inside = two,
        ban = lib.banned_by(bans, restricted) ~= nil, legal_banned = lib.banned_by(bans, legal) ~= nil,
        legal_sold = own, legal_owner = owner, banned_sold = sale(held), bin_sold = sale(bin)}
end

local function active_ban_run(run)
    return run and RUN == run and run.args.trial == 'p4_ban' and run.at <= tick()
        and run.save == df.global.world.cur_savegame.save_dir and run.tracked.site == df.global.plotinfo.site_id
end

-- Record an exact transfer in the same callback as the verified automated click.
function watch_ban_press(trade)
    local run = RUN
    if not active_ban_run(run) then return nil end
    local depot = trade.bld
    if not (depot and depot.id == run.args.depot and run.tracked.visit == trade.mer) then return nil end
    local a = run.args
    local before = READ.p4_ban(a, run.tracked)
    if not (before and before.same_visit and before.bin_at_depot and before.ban and not before.legal_banned
            and before.legal_inside and before.banned_inside and not before.legal_sold
            and not before.banned_sold and not before.bin_sold) then return nil end
    local bin = df.item.find(a.bin)
    local legal_selected = false
    for i = 0, #trade.goodflag[1] - 1 do
        if trade.goodflag[1][i].selected then
            local root = trade.good[1][i]
            if root.id == a.legal then
                if legal_selected then return nil end
                legal_selected = true
            else
                local steps = 0
                while root do
                    if root == bin or root.id == a.banned then return nil end
                    steps = steps + 1
                    if steps > 32 then return nil end
                    root = dfhack.items.getContainer(root)
                end
            end
        end
    end
    if not legal_selected then return nil end
    local completed = false
    return function()
        if completed then return end
        completed = true
        if not active_ban_run(run) then return end
        local after = READ.p4_ban(a, run.tracked)
        if after and after.same_visit and after.bin_at_depot and after.ban and after.legal_sold
                and after.legal_owner == before.civ and not after.legal_banned and not after.legal_inside
                and after.banned_inside and not after.banned_sold and not after.bin_sold then
            run.tracked.press = {tick = tick(), civ = before.civ, bin_id = a.bin, depot_id = depot.id,
                banned_id = a.banned, legal_id = a.legal, selected_from_bin = {a.legal}}
        end
    end
end

local function taboo_item(item, taboo, trade, seen)
    if seen[item.id] then return false end
    seen[item.id] = true
    if taboo.wood and trade.has_wood(item) or taboo.animal and trade.has_animal(item) then return true end
    for _, child in ipairs(dfhack.items.getContainedItems(item)) do
        if taboo_item(child, taboo, trade, seen) then return true end
    end
    return false
end

local function elf(c)
    local h = df.historical_entity.find(c)
    local raw = h and df.creature_raw.find(h.race)
    return raw and raw.creature_id == 'ELF'
end

function READ.p4_elf(a)
    local legal, held = df.item.find(a.legal or -1), df.item.find(a.taboo or -1)
    if not (a.civ and elf(a.civ) and legal and held and legal.id ~= held.id) or artifact(legal) or artifact(held) then
        return nil, 'name an elven civilisation and separate non-artifact legal and taboo goods'
    end
    local active = caravan(a.civ)
    local trade = reqscript('ai-feat-trade')
    local objections = active and trade.objects_to(active) or a.objections
    if not objections then return nil, 'there is no live elven caravan' end
    local own, owner = sale(legal)
    return {elf_here = active ~= nil, civ = a.civ, legal_id = a.legal, taboo_id = a.taboo,
        taboo = taboo_item(held, objections, trade, {}), legal_taboo = taboo_item(legal, objections, trade, {}),
        legal_sold = own, legal_owner = owner, taboo_sold = sale(held)}
end

function READ.p4_delivery(a)
    local depot, u, item = built(a.depot, 'TradeDepot'), df.unit.find(a.unit or -1), df.item.find(a.item or -1)
    if not (depot and u and item and a.home and dfhack.units.isCitizen(u) and not artifact(item)) then
        return nil, 'name a built depot, resident, non-artifact item and home tile'
    end
    local p, job = point(u.pos), u.job.current_job
    local job_id, delivered
    if job and job.job_type == df.job_type.BringItemToDepot and dfhack.job.getHolder(job) == depot then
        for _, link in ipairs(job.items) do if link.item and link.item.id == item.id then job_id = job.id end end
    end
    for _, ci in ipairs(depot.contained_items) do
        if ci.item and ci.item.id == item.id and ci.use_mode == df.building_item_role_type.TEMP then delivered = true end
    end
    return {unit_id = u.id, position = p, job_id = job_id, item_id = item.id, depot_id = depot.id,
        held = dfhack.items.getHolderUnit(item) == u, delivered = delivered == true,
        at_depot = inside(p, depot), at_home = close(p, a.home), walk_group = group(p), home_group = group(a.home)}
end

local WEATHER = {MaterialDust = true, MaterialGas = true, MaterialVapor = true, ItemCloud = true}

function READ.p4_weather(a)
    local u = df.unit.find(a.unit or -1)
    local p, q = a.approach, a.shelter
    if not (u and dfhack.units.isActive(u) and (dfhack.units.isCitizen(u) or u.flags1.merchant) and p and q) then
        return nil, 'name an outside approach tile, a sheltered tile and the citizen or merchant using it'
    end
    local function tile(pos) return B().tile_info(pos.x, pos.y, pos.z) end
    local out, sheltered = tile(p), tile(q)
    local roof = sheltered and B().tile_info(q.x, q.y, q.z + 1)
    if not (out and out.outside == true and sheltered and sheltered.outside == false
            and (sheltered.subterranean == true or roof and (roof.shape == 'WALL' or roof.shape == 'FLOOR'))) then
        return nil, 'the two tiles are not a known outside and sheltered pair'
    end
    local function same(s, r) return s.x == r.x and s.y == r.y and s.z == r.z end
    local syndrome = reqscript('ai-syndromes').material_syndromes
    local function spatter(r)
        local block = dfhack.maps.getTileBlock(r.x, r.y, r.z)
        if not block then error('the weather tile block is unreadable') end
        local n = 0
        for _, ev in ipairs(block.block_events) do
            if ev:getType() == df.block_square_event_type.material_spatter then
                local amt = ev.amount[r.x % 16][r.y % 16]
                if amt > 0 and syndrome(ev.mat_type, ev.mat_index) then n = n + amt end
            end
        end
        return n
    end
    local op, qp, oc, qc = spatter(p), spatter(q), 0, 0
    for i, f in ipairs(df.global.flows) do
        if i > 10000 then return nil, 'the native weather flow read went past its bound' end   -- a guess
        local po, qo = same(f.pos, p), same(f.pos, q)
        if (po or qo) and f.density > 0 and WEATHER[df.flow_type[f.type]] and syndrome(f.mat_type, f.mat_index) then
            if po then oc = oc + f.density end
            if qo then qc = qc + f.density end
        end
    end
    return {unit_id = u.id, occupied = same(u.pos, q), outside_flow = oc, shelter_flow = qc, outside_spatter = op,
        shelter_spatter = qp, outside_trace = oc + op, shelter_trace = qc + qp, position = point(u.pos)}
end

local function visitor(a)
    local u = df.unit.find(a.unit or -1)
    local b, raised, down = bridge(a)
    if not (u and b and a.home and dfhack.units.isActive(u) and dfhack.units.isAlive(u)
            and dfhack.units.isVisiting(u) and not dfhack.units.isCitizen(u)
            and not dfhack.units.isResident(u) and not dfhack.units.isMerchant(u) and not dfhack.units.isDiplomat(u)) then
        return nil, 'name an active visitor, inner bridge and home tile'
    end
    local p, dest = point(u.pos), point(u.path.dest)
    local walk, home = group(p), group(a.home)
    if not (walk and home and walk > 0 and home > 0) then return nil, 'the native walk groups could not be read' end
    local attempted = down and close(dest, a.home) and G().bridge_steps(u, b) ~= nil
    return {unit_id = a.unit, bridge_id = b.id, position = p, destination = dest, attempt = attempted,
        raised = raised, reached = close(p, a.home), split = walk ~= home,
        walk_group = walk, home_group = home}
end
READ.p4_visitor = visitor

function READ.p4_relic(a)
    local r, why = visitor(a)
    if not r then return nil, why end
    local display, it = built(a.display, 'DisplayFurniture'), df.item.find(a.item or -1)
    if not (display and artifact(it)) then return nil, 'the named native relic or display could not be read' end
    local ref = dfhack.items.getGeneralRef(it, df.general_ref_type.IS_ARTIFACT)
    if not ref or not id(ref.artifact_id) then return nil, 'the displayed item has no readable artifact identity' end
    local x, y, z = reqscript('ai-util').item_pos(it)
    local at = point({x = x, y = y, z = z})
    if not at then return nil, 'the relic position could not be read' end
    local holder = dfhack.items.getHolderBuilding(it)
    local assigned = false
    for _, n in ipairs(display.displayed_items) do if n == a.item then assigned = true break end end
    r.artifact_id, r.item_id, r.display_id = ref.artifact_id, a.item, a.display
    r.displayed = assigned and holder ~= nil and holder.id == a.display
    r.relic_moved, r.relic_position = not inside(at, display), at
    return r
end

local function defaults(a)
    if not a.depot and (a.trial == 'p4_wagon' or a.trial == 'p4_pack' or a.trial == 'p4_delivery' or a.trial == 'p4_ban') then
        for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do
            if built(b.id, 'TradeDepot') then a.depot = b.id; break end
        end
    end
    if a.trial == 'p4_elf' then
        for _, c in ipairs(df.global.plotinfo.caravans) do
            if (not a.civ or a.civ == c.entity) and elf(c.entity) and caravan(c.entity) then
                a.civ, a.objections = c.entity, reqscript('ai-feat-trade').objects_to(c)
                break
            end
        end
    end
end

local function ready(a, f)
    if a.trial == 'p4_refit' then return a.old_depot ~= a.depot and f.old_present and f.old_built and f.bridge_down end
    if a.trial == 'p4_ban' then
        return f.bin_at_depot and f.same_visit and f.legal_inside and f.banned_inside
            and not (f.ban or f.legal_banned or f.bin_sold or f.banned_sold or f.legal_sold)
    end
    if a.trial == 'p4_elf' then return f.elf_here and f.taboo and not (f.legal_taboo or f.legal_sold or f.taboo_sold) end
    if a.trial == 'p4_relic' then return f.displayed and not f.relic_moved end
    return true
end

local function reading(run, facts)
    return {trial = run.args.trial, run = run.mark, save = run.save, staged_at = run.at, tick = tick(), facts = facts,
        targets = run.args, site_id = run.args.trial == 'p4_ban' and run.tracked.site or df.global.plotinfo.site_id,
        fps = df.global.enabler and df.global.enabler.calculated_fps}
end

function stage(args, dry, mark, force_home)
    if not dry then RUN = nil end
    local function reject(why) return {ok = false, rejected = true, never = true, error = why} end
    if not READ[args.trial] then return reject('unknown P4 trial') end
    local a = args_of(args)
    defaults(a)
    local tracked = {}
    if a.trial == 'p4_ban' then
        tracked.site = id(df.global.plotinfo.site_id)
        if not tracked.site then return reject('the staged trade site could not be read') end
    end
    local f, why = READ[a.trial](a, tracked)
    if not f then return reject(why) end
    if not ready(a, f) then return reject('the native starting condition for ' .. a.trial .. ' is absent') end
    if (a.trial == 'p4_wagon' or a.trial == 'p4_refit') and f.wagons == 0 and D().wagons_come() ~= true then
        return reject('this fort has no wagon present and wagon eligibility could not be proved')
    end
    local forced
    if (a.trial == 'p4_wagon' or a.trial == 'p4_pack' or a.trial == 'p4_refit')
            and lord(a) == df.global.plotinfo.civ_id and a.force and not caravan(lord(a)) then
        forced = force_home({}, dry)
        if not forced.ok then return reject(forced.error or 'the home caravan refused staging') end
    end
    if dry then return {ok = true, dry_run = true, what = a.trial} end
    local run = {args = a, tracked = tracked, mark = mark, save = df.global.world.cur_savegame.save_dir, at = tick()}
    RUN = run
    return {ok = true, what = a.trial, caravan_called = forced ~= nil, probe = reading(run, f)}
end

function facts(trial, mark)
    if trial == 'p4_ban' and not active_ban_run(RUN) then return nil end
    local run = RUN
    if not (run and run.args.trial == trial and run.mark == mark and run.at <= tick()
            and run.save == df.global.world.cur_savegame.save_dir) then return nil end
    local f = READ[trial](run.args, run.tracked)
    if f then return reading(run, f) end
end
