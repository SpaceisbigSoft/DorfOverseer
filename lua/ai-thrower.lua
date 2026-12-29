-- ai-thrower (0.118): why a siege engine that is to be kept loaded holds nothing: every link of its loading, read only.
--
-- As DF does it (df-structures 53.17-r1; what is inferred is said so): `action` other than NotInUse -> DF puts a Load* job into the
-- building's own list (LoadBoltThrower: skill and labour SIEGEOPERATE) -> somebody with the labour, his burrows and a way to both
-- ends takes it -> a stack of bolts that fits job.job_items hangs on it (inferred: one no squad has claimed) -> it lies in the engine
-- (contained_items, use_mode TEMP: so DFHack's own sort/places.lua counts "<n> bolts").
--   chain(b)   {link = the first link that does not hold, in words,
--               job = {id, worker, items, held, now (do_now), posted, wants = {item, subtype, n, flags}},     nil: no such job stands
--               bolts = {all, inside, carried, near = in reach of the engine, near_free = of those claimed by no squad or hunter,
--                        booked = in some job, barred = forbidden, for the dump or to melt, away = no way there},
--               hands = {n = grown, in no squad, with the labour, near = can walk to it, idle, kept = their burrows leave it out},
--               alert = the civilians' alarm is up}
--@module = true

BOLTS = 'ITEM_AMMO_BOLTS'

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end
function GAME.squads()
    local out = {}
    for _, id in ipairs(reqscript('ai-util').fort_entity().squads) do
        local sq = df.squad.find(id)
        if sq then out[#out + 1] = sq end
    end
    return out
end
function GAME.hunters() return df.global.plotinfo.equipment.hunter_ammunition end
function GAME.ammo() return df.global.world.items.other.AMMO end
function GAME.at(it)               -- (DFHack answers with three numbers)
    local x, y, z = dfhack.items.getPosition(it)
    return x and {x = x, y = y, z = z} or nil
end
-- (0.118n2) who carries it, a quiver or a bag between them: getHolderUnit knows only the outermost thing, so the 250 bolts in ten
-- quivers were told as lying in the engine's reach (B, 27 Dec: "244 in reach, 0 carried")
function GAME.holder(it)
    for _ = 1, 5 do
        local u = dfhack.items.getHolderUnit(it)
        if u then return u end
        it = dfhack.items.getContainer(it)
        if not it then return nil end
    end
end
function GAME.folk() return dfhack.units.getCitizens(true) end
function GAME.adult(u) return dfhack.units.isAdult(u) end
function GAME.labour(u) return u.status.labors[df.unit_labor.SIEGEOPERATE] end
function GAME.worker(j) return dfhack.job.getWorker(j) end
function GAME.in_burrow(id, p)
    local b = df.burrow.find(id)
    return b ~= nil and dfhack.burrows.isAssignedTile(b, xyz2pos(p.x, p.y, p.z))
end
function GAME.alert() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end

-- the stacks a squad or the hunters claim: {[item id] = true}
function claims()
    local out = {}
    local function add(list) for _, a in ipairs(list) do for _, id in ipairs(a.assigned) do out[id] = true end end end
    for _, sq in ipairs(GAME.squads()) do add(sq.ammo.ammunition) end
    add(GAME.hunters())
    return out
end

-- the walk groups beside the engine (its own tile may be none)
function beside(b)
    local out = {}
    for dx = b.x1 - 1, b.x2 + 1 do
        for dy = b.y1 - 1, b.y2 + 1 do
            local g = try(GAME.group, {x = dx, y = dy, z = b.z})
            if g and g > 0 then out[g] = true end
        end
    end
    return out
end

function load_job(b)
    for _, j in ipairs(b.jobs) do
        if tostring(df.job_type[j.job_type]):find('^Load') then return j end
    end
end

local function wants(j)
    local e = j.job_items.elements[0]
    if not e then return nil end
    local flags = {}
    for _, f in ipairs({'flags1', 'flags2', 'flags3'}) do
        try(function() for k, v in pairs(e[f]) do if v == true then flags[#flags + 1] = tostring(k) end end end)
    end
    table.sort(flags)
    return {item = df.item_type[e.item_type], subtype = e.item_subtype, n = e.quantity, flags = #flags > 0 and table.concat(flags, ' ') or nil}
end

local function job_row(b)
    local j = load_job(b)
    if not j then return nil end
    return {id = j.id, worker = GAME.worker(j) ~= nil, items = #j.items, held = j.flags.suspend or nil, now = j.flags.do_now or nil,
            posted = try(function() return j.posting_index >= 0 end), wants = try(wants, j)}
end

local function bolt_row(b, ways, claimed)
    local r = {all = 0, inside = 0, carried = 0, near = 0, near_free = 0, booked = 0, barred = 0, away = 0}
    for _, c in ipairs(b.contained_items) do
        if c.use_mode == df.building_item_role_type.TEMP then r.inside = r.inside + c.item:getStackSize() end
    end
    for _, it in ipairs(GAME.ammo()) do
        local f = it.flags
        if try(function() return it.subtype.id end) == BOLTS and not (f.trader or f.removed or f.garbage_collect or f.hostile or f.in_building) then
            local n, k = it:getStackSize(), nil
            r.all = r.all + n
            if f.forbid or f.dump or f.melt then k = 'barred'
            elseif f.in_inventory and GAME.holder(it) then k = 'carried'      -- (a bolt in a bin is in an inventory too)
            elseif f.in_job then k = 'booked'
            else
                local p = GAME.at(it)
                k = p and ways[GAME.group(p)] and 'near' or 'away'
                if k == 'near' and not claimed[it.id] then r.near_free = r.near_free + n end
            end
            r[k] = r[k] + n
        end
    end
    return r
end

local function hand_row(b, ways)
    local r, at = {n = 0, near = 0, idle = 0, kept = 0}, {x = b.centerx, y = b.centery, z = b.z}
    for _, u in ipairs(GAME.folk()) do
        if u.military.squad_id < 0 and GAME.adult(u) and GAME.labour(u) then
            r.n = r.n + 1
            if ways[GAME.group(u.pos)] then
                local kept = #u.burrows > 0
                for _, id in ipairs(u.burrows) do if GAME.in_burrow(id, at) then kept = false break end end
                if kept then r.kept = r.kept + 1
                else
                    r.near = r.near + 1
                    if u.job.current_job == nil then r.idle = r.idle + 1 end
                end
            end
        end
    end
    return r
end

function operator_report(b) return hand_row(b, beside(b)) end

function first_gap(use, j, bolts, hands)
    if bolts.inside > 0 then return 'loaded' end
    if use == 'NotInUse' then return 'it is set not in use' end
    if j and j.held then return 'its job is suspended' end
    if j and j.worker then return j.items > 0 and 'somebody brings bolts' or 'somebody is at it without a bolt' end
    local why = hands.n == 0 and 'nobody has the labour' or hands.near == 0 and 'no operator may or can go there'
        or bolts.near == 0 and 'no bolt lies in its reach' or bolts.near_free == 0 and 'every bolt in its reach is claimed'
        or 'bolts and operators are there'
    return (j and 'nobody takes its job: ' or 'no job to load it stands: ') .. why
end

function chain(b, claimed)
    local ways = beside(b)
    local j, bolts, hands = job_row(b), bolt_row(b, ways, claimed or claims()), hand_row(b, ways)
    return {job = j, bolts = bolts, hands = hands, alert = GAME.alert() or nil, link = first_gap(df.siegeengine_action[b.action], j, bolts, hands)}
end

-- for ai-siege's report: the AI's own bolt throwers that stand
function tell(rows)
    local claimed
    for _, r in ipairs(rows) do
        if r.ai and r.built and r.kind == 'boltthrower' then
            local ok, c = pcall(function()
                claimed = claimed or claims()
                return chain(df.building.find(r.id), claimed)
            end)
            r.chain = ok and c or {error = tostring(c):sub(1, 160)}
        end
    end
end
