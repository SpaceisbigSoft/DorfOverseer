-- Small helpers shared by the AI's Lua modules (13c): the fort's entity, the
-- game's absolute tick, the save's site data, and whether an item is free for
-- a new job. Each was copied into many modules, and the copies had drifted.
--
-- A module takes it with `local U = reqscript('ai-util')`; the tests load a
-- module through tests/lua_modules_util.py, which hands it this one.
--@module = true

TICKS_PER_DAY = 1200
TICKS_PER_MONTH = 28 * TICKS_PER_DAY
TICKS_PER_YEAR = 403200

-- (r1g9) Which world and fort is loaded: the world's name and the site id
-- ("Usnuspbuzong#1430"). Never the save folder's name: DF's seasonal autosave
-- rotates it (autosave 1, 2, 3), and state keyed on it (the whole-map water
-- survey, the cleanup's passes, cached sections) was thrown away every
-- season. Another save of the same world and site (a copy) is told apart by
-- SC_MAP_UNLOADED, which every module with such state handles. Without a
-- world name (a test fake), the save folder as before.
function world_name()
    local ok, w = pcall(function()
        local n = df.global.world.world_data.name
        local s
        pcall(function() s = dfhack.translation.translateName(n) end)
        if type(s) ~= 'string' or s == '' then s = n.first_name end
        return s
    end)
    if ok and type(w) == 'string' and w ~= '' then return w end
    local okd, dir = pcall(function() return df.global.world.cur_savegame.save_dir end)
    return (okd and dir ~= nil) and tostring(dir) or '?'
end

function fort_id()
    local oks, site = pcall(function() return df.global.plotinfo.site_id end)
    return world_name() .. '#' .. tostring(oks and site or '?')
end

-- The fort's own entity (the site government), or nil.
function fort_entity()
    return df.historical_entity.find(df.global.plotinfo.group_id)
end

-- Ticks since the world began, from a year and its tick (an event's
-- year/year_tick); with no arguments, now. Not protected: a caller that may
-- run with no world loaded wraps it in pcall.
function abs_tick(year, tick)
    if year == nil then year, tick = df.global.cur_year, df.global.cur_year_tick end
    return year * TICKS_PER_YEAR + tick
end

-- (0.105.48, K2/K3 round 2) The one rule for "the brain away", used by the
-- gate watcher (ai-gates-watch-look brain_away) and ai-status's away watcher: no
-- word from the brain for BRAIN_AWAY_TICKS game ticks (five days: a slow
-- unattended fort reports every 2400) AND no status poll from the overseer
-- (its 2 s heartbeat) for BRAIN_AWAY_REAL_S real seconds. A slow live brain
-- still polls: never away. Never polled: the ticks alone decide. Pure.
-- now/last_tick: game ticks; real/last_real: os.time() seconds.
BRAIN_AWAY_TICKS = 6000
BRAIN_AWAY_REAL_S = 180
function brain_away(now, last_tick, real, last_real, ticks, real_s)
    ticks = ticks or BRAIN_AWAY_TICKS
    real_s = real_s or BRAIN_AWAY_REAL_S
    if type(now) ~= 'number' or type(last_tick) ~= 'number' then return false end
    if now - last_tick <= ticks then return false end
    if type(last_real) == 'number' and type(real) == 'number' and real >= last_real
            and real - last_real <= real_s then
        return false                  -- the overseer still polls: a slow brain, not an absent one
    end
    return true
end

-- --- per-report shared walks (0.105.40, E3) ---------------------------------------
--
-- A full report walked the units dozens of times: each section (and each part
-- of the threats, the military, the needs...) asked DFHack for the citizens
-- or walked world.units.active itself. The game stands still for the length
-- of one dfhack-run call, so one walk serves them all: the bridge's
-- build_state sets REPORT_CTX here (report_begin) and clears it at the end
-- (report_end). Outside a report (an action, a test) every call walks afresh,
-- exactly as before. The lists hold the same units in the same order as the
-- walk they replace; citizens() hands out a copy (a caller may sort it), the
-- others are shared and read-only.
REPORT_CTX = nil

function report_begin(ctx)
    REPORT_CTX = ctx or {}
    REPORT_CTX.walks = REPORT_CTX.walks or {units = 0, items = 0, citizens = 0}
    pcall(pace_slices)      -- (0.106 speed) the sliced walks' budgets, below
    return REPORT_CTX
end

function report_end() REPORT_CTX = nil end

-- `build()` once a report under `key` (outside one: every call). A build that
-- throws is not kept.
function report_memo(key, build)
    local c = REPORT_CTX
    if not c then return build() end
    local m = c.memo
    if not m then m = {}; c.memo = m end
    local v = m[key]
    if v == nil then
        v = build()
        if v == nil then m[key] = false else m[key] = v end
        return v
    end
    if v == false then return nil end
    return v
end

-- (0.114) The same for what the dangers' readers walk, and for the length of one look of a watch too (LOOKING: set by
-- ai-watches). Only for what no action of the same look changes: where the units stand.
LOOKING = nil
function look_memo(key, build)
    local c = LOOKING or REPORT_CTX
    if not c then return build() end
    c.memo = c.memo or {}
    if c.memo[key] == nil then c.memo[key] = build() end
    return c.memo[key]
end

local function copy_list(l)
    local out = {}
    for i = 1, #l do out[i] = l[i] end
    return out
end

-- dfhack.units.getCitizens(...), asked once a report for each set of arguments
-- (a fresh copy to each caller).
-- (Called with the caller's own arguments, as many as it gave.)
function citizens(...)
    local c = REPORT_CTX
    if not c then return dfhack.units.getCitizens(...) end
    c.citizens = c.citizens or {}
    local key = select('#', ...) .. ':' .. tostring((...)) .. ':' .. tostring((select(2, ...)))
    local l = c.citizens[key]
    if not l then
        l = dfhack.units.getCitizens(...)
        c.citizens[key] = l
        c.walks.citizens = c.walks.citizens + 1
    end
    return copy_list(l)
end

-- (1 Jan) The fort's own: citizens(true) leaves DF's residents out (soldiers and bards who moved in): a human swordsman died of
-- thirst on the cavern way's stair, shut in there, and no count saw him (night 8). Whoever asks `who is out there, whom does
-- this shut in` asks here. A guest who lives in the caverns (a monster slayer) keeps nothing open: ai-well-safety lives_there.
function ours()
    local out, own, rest = citizens(true), {}, nil
    pcall(function()
        for _, u in ipairs(out) do own[u.id] = true end
        for _, u in ipairs(citizens(false)) do
            if not own[u.id] then
                rest = rest or reqscript('ai-well-safety').lives_there
                local ok, away = pcall(rest, u)
                if ok and not away then out[#out + 1] = u end
            end
        end
    end)
    return out
end

-- (0.110 r3) Does this work detail give its labours to that dwarf? (its mode unread: it may)
function detail_gives(d, id)
    local ok, yes = pcall(function()
        local mode = df.work_detail_mode[d.flags.mode]
        if mode == 'EverybodyDoesThis' then return true end
        if mode == 'NobodyDoesThis' then return false end
        for _, x in ipairs(d.assigned_units) do if x == id then return true end end
        return false
    end)
    return not ok or yes
end

-- The labours he holds that no work detail gives him (by hand, or by a detail he has left): DF takes them away when it
-- works his labours out anew, so whoever takes a dwarf off his work keeps these names and gives them back.
function own_labors(u, details)
    local out = {}
    pcall(function()
        details = details or df.global.plotinfo.labor_info.work_details
        for l, on in ipairs(u.status.labors) do
            local name = type(l) == 'string' and l or df.unit_labor[l]
            if on and name then
                local carried = false
                for _, d in ipairs(details) do if d.allowed_labors[l] and detail_gives(d, u.id) then carried = true break end end
                if not carried then table.insert(out, name) end
            end
        end
    end)
    return out
end

local function list_of(vec)
    local out = {}
    for _, v in ipairs(vec) do out[#out + 1] = v end
    return out
end

-- world.units.active: the vector itself outside a report, a list of the same
-- units (same order) walked once inside one.
function units_active()
    local c = REPORT_CTX
    if not c then return df.global.world.units.active end
    if not c.units_active then
        c.units_active = list_of(df.global.world.units.active)
        c.walks.units = c.walks.units + 1
    end
    return c.units_active
end

-- world.items.all, as units_active.
function items_all()
    local c = REPORT_CTX
    if not c then return df.global.world.items.all end
    if not c.items_all then
        c.items_all = list_of(df.global.world.items.all)
        c.walks.items = c.walks.items + 1
    end
    return c.items_all
end

-- A copy of a plain table (a decoded save record) all the way down: the same
-- keys and values, the same metatables; a table met twice is copied once.
function deep_copy(v, seen)
    if type(v) ~= 'table' then return v end
    seen = seen or {}
    if seen[v] then return seen[v] end
    local out = {}
    seen[v] = out
    for k, x in pairs(v) do out[deep_copy(k, seen)] = deep_copy(x, seen) end
    local mt = getmetatable(v)
    if mt ~= nil then setmetatable(out, mt) end
    return out
end

-- The save's site data under `key`, or `default` when there is none, it
-- can't be read, or (a table default) it isn't a table.
local function plain_get(key, default)
    local ok, d = pcall(function() return dfhack.persistent.getSiteData(key, default) end)
    if not ok then return default, false end
    if d == nil then return default, true end
    if type(default) == 'table' and type(d) ~= 'table' then return default, false end
    return d, true
end

-- Saves `value` as the site data under `key`. Returns true, or false and
-- the error (callers that only log it may ignore it; none should need to
-- guess why a value didn't stick).
function site_put(key, value)
    local ok, err = pcall(function() dfhack.persistent.saveSiteData(key, value) end)
    if ok then return true end
    return false, tostring(err)
end

-- --- is an item free for a new job? ------------------------------------------------
--
-- The one list (13c). Before it, about a dozen copies disagreed: some missed
-- rotten, encased, on fire, a spider web, owned, an artifact, evidence of a
-- murder or a dead dwarf's belongings, some missed the dump or a job, and
-- some counted an item in a dwarf's hands. In checking order: what the fort
-- can never use first, then what a job holds, then what the player (or the
-- AI) set aside, then what a unit carries. `in_inventory` alone is not a
-- reason: DF sets it for an item in a bin or barrel too.
UNFREE = {
    {'removed', 'gone'}, {'garbage_collect', 'gone'},
    {'construction', 'in a building'}, {'in_building', 'in a building'},
    {'encased', 'encased'},
    {'trader', 'a trader\'s'}, {'hostile', 'an enemy\'s'}, {'owned', 'owned by a dwarf'},
    {'artifact', 'an artifact'}, {'murder', 'evidence of a murder'}, {'dead_dwarf', 'a dead dwarf\'s'},
    {'rotten', 'rotten'}, {'on_fire', 'on fire'}, {'spider_web', 'a spider web'},
    {'in_job', 'taken by a job'}, {'forbid', 'forbidden'}, {'dump', 'marked for the dump'},
}

-- nil when the item is free, else the flag that stops it ('held' for an
-- item a unit carries) and why in words. `allow` (optional): a set of flag
-- names (and 'held') the caller doesn't mind, e.g. {in_job = true} to count
-- stock a job may be using, {held = true} to skip the holder look-up.
function item_unfree(it, allow)
    local f = it.flags
    for _, row in ipairs(UNFREE) do
        local name = row[1]
        if f[name] and not (allow and allow[name]) then return name, row[2] end
    end
    if f.in_inventory and not (allow and allow.held) then
        local ok, u = pcall(dfhack.items.getHolderUnit, it)
        if ok and u ~= nil then return 'held', 'carried' end
    end
    return nil
end

function item_free(it, allow)
    return item_unfree(it, allow) == nil
end

-- (0.113) Is the item part of or kept in no building? What a bench has made lies in it, held by it, till a hauler comes
-- (B, 257: 25 to 44 pieces of furniture waited for one, up to 84 days): that is the fort's to use all the same.
function item_loose(it)
    local b = dfhack.items.getHolderBuilding(it)
    if not b then return true end
    local t = df.building_type[b:getType()]
    return t == 'Workshop' or t == 'Furnace'
end

-- (0.113) The job that would carry this item to a store and that nobody has taken yet, else nil.
STORE_JOBS = {StoreItemInStockpile = true, StoreItemInBin = true, StoreItemInBarrel = true}
function idle_haul(it)
    if not it.flags.in_job then return nil end
    local ref = dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
    local j = ref and ref.data.job
    if j and STORE_JOBS[df.job_type[j.job_type]] and not dfhack.job.getWorker(j) then return j end
    return nil
end

-- (0.113) Held by a building, but only left lying in the shop that made it: as good as in store, and DF's builders
-- fetch it there. B, y257: no furniture pile, so 5 chairs, 6 tables and the nobles' racks lay in the mason's shop
-- all year, counted as none, and 60 more were ordered at the fort's one mason's bench (the slabs: 0.105.94).
function in_shop(it)
    local ok, yes = pcall(function()
        local b = dfhack.items.getHolderBuilding(it)
        local t = b and b:getType()
        return b ~= nil and (t == df.building_type.Workshop or t == df.building_type.Furnace)
    end)
    return ok and yes == true
end

-- --- near danger? -------------------------------------------------------------------
--
-- (0.105.27, moved from ai-military-gear) Where the live dangers stand, and
-- whether a tile lies within DANGER_TILES of one (and 3 levels): no dwarf is
-- sent there for an item (a field of the dead under fire is no place to fetch
-- a sword), and the disposal actions leave such items alone.
DANGER_TILES = 20

-- {{x, y, z}...}: every live unit that is a danger or an invader, but a
-- caged or chained captive. danger_spots_read (0.119 n4): also how many could not be read (the whole list: 1).
function danger_spots() return (danger_spots_read()) end

function danger_spots_read()
    local out, unread = {}, 0
    local okl, active = pcall(units_active)     -- (0.105.40) the report's one walk
    if not okl or not active then unread = 1 end
    for _, u in ipairs(okl and active or {}) do
        local ok, bad = pcall(function()
            local Un = dfhack.units
            -- (0.105.2 review) a caged or chained captive is no danger
            local f1 = u.flags1
            if f1 and (f1.caged or f1.chained) then return false end
            return not Un.isDead(u) and (Un.isDanger(u) or Un.isInvader(u))
        end)
        if not ok then unread = unread + 1 end
        if ok and bad then
            local x, y, z = dfhack.units.getPosition(u)
            if x then table.insert(out, {x = x, y = y, z = z}) else unread = unread + 1 end
        end
    end
    return out, unread
end

-- true if (x, y, z) lies within `tiles` (default DANGER_TILES, walked
-- across: |dx| + |dy|) and 3 levels of a spot.
function near_danger(spots, x, y, z, tiles)
    tiles = tiles or DANGER_TILES
    for _, d in ipairs(spots or {}) do
        if math.abs(d.x - x) + math.abs(d.y - y) <= tiles and math.abs(d.z - z) <= 3 then
            return true
        end
    end
    return false
end

-- --- the cistern's tiles ------------------------------------------------------------
--
-- (0.105.27) The tiles the AI's cistern fills ("x,y,z" = true): its room on
-- its level, the tunnel on the source's level (all of it but the plug, the
-- last tile, beside the source), and the shaft from the room's level to the
-- source's; and the same for every retired cistern (its room always, its
-- tunnel and shaft when the record has them). The AI forbids what lies there
-- before the flood (ai-builder-cistern forbid_items_on); the disposal actions
-- and the census leave those items be. Read from the save (the cistern's
-- records), so no builder load is needed. {} with no cistern.
CISTERN_KEY = 'ai-overseer/cistern'

local function add_cistern(set, p, planned_drain)
    if type(p) ~= 'table' or type(p.cistern) ~= 'table' then return end
    local c = p.cistern
    local z = c.z
    if type(z) ~= 'number' then return end
    for y = c.y1, c.y2 do
        for x = c.x1, c.x2 do set[x .. ',' .. y .. ',' .. z] = true end
    end
    local zi = tonumber(p.intake_z) or z
    local path = type(p.tunnel_path) == 'table' and p.tunnel_path or {}
    for i = 1, #path - 1 do              -- the last tile is the plug
        local q = path[i]
        if type(q) == 'table' and q.x and q.y then set[q.x .. ',' .. q.y .. ',' .. zi] = true end
    end
    if type(p.shaft) == 'table' and p.shaft.x and p.shaft.y then
        for zz = math.min(z, zi), math.max(z, zi) do set[p.shaft.x .. ',' .. p.shaft.y .. ',' .. zz] = true end
    end
    local drain = p.drain or planned_drain
    if type(drain) == 'table' then
        for _, key in ipairs({'overflow', 'drain', 'basin'}) do
            for _, cell in ipairs(drain[key] or {}) do set[cell.x .. ',' .. cell.y .. ',' .. cell.z] = true end
        end
    end
end

function cistern_tiles()
    local set = {}
    pcall(function()
        local d = site_get(CISTERN_KEY, {})
        if type(d) == 'table' then
            local pending = d.drain and d.drain.state ~= 'unavailable' and d.drain.design
            add_cistern(set, d.plan, pending)
        end
    end)
    pcall(function()
        for _, r in ipairs(site_get(CISTERN_KEY .. '/retired', {})) do
            pcall(add_cistern, set, r)
        end
    end)
    return set
end

-- --- why an item is forbidden ----------------------------------------------------
--
-- (0.105.27 disposal fixes) The ONE classifier the census (ai-census
-- items.forbidden) and the disposal actions (ai-disposal) both use, so what
-- the census counts is what the actions act on. Who set item_flags.forbid
-- can't be read, so a forbidden item is put down to a reason from its
-- signature, first match wins:
--   ai          on the cistern's tiles (cistern_tiles above)
--   dumped      lying in a garbage dump zone (ctx.in_dump)
--   own_dead    the dead_dwarf flag, an owner who is dead, or a body (or a
--               part) of one of the fort's own: its race AND its civ (a civ
--               that can't be read counts as the fort's)
--   other_dead  a body or part of another race or civ, or what the dead wore
--               or carried (DEAD_GEAR) lying on the ground within the 3x3
--               round such a body; or (0.118q) come from outside (from_outside)
--               and lying outside every stockpile, its dead one rotted away
--   used_ammo   ammo on the ground outside a stockpile (ctx.in_stockpile)
--   unknown     the rest: maybe the player's
-- An item that isn't forbidden is 'free'. The second value says whether it
-- is a body or a part: 'own', 'other', or nil.
DEAD_GEAR = {WEAPON = true, ARMOR = true, HELM = true, SHOES = true, GLOVES = true, PANTS = true,
             SHIELD = true, AMMO = true, QUIVER = true, BACKPACK = true, FLASK = true, CROWN = true,
             RING = true, EARRING = true, BRACELET = true, AMULET = true, SCEPTER = true}
CORPSE_KINDS = {CORPSE = true, CORPSEPIECE = true}
-- (0.105.28) every dead creature's item type DF 50 has (df-structures
-- item_type: CORPSE, CORPSEPIECE and REMAINS, the remains of vermin and small
-- creatures, which carry a race but no unit). All are bodies to the
-- classifier (corpse_side, fort_remains); only CORPSE_KINDS mark the tiles
-- whose gear is a dead other's (a dead rat by a helm says nothing of it).
DEAD_KINDS = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}

local function tkey(x, y, z) return x .. ',' .. y .. ',' .. z end

-- The item's type name ('WEAPON'...), or nil.
function item_kind(it)
    local ok, k = pcall(function() return df.item_type[it:getType()] end)
    if ok and type(k) == 'string' then return k end
    return nil
end

-- Where the item is (through its holder or container): x, y, z, or nil off the map.
function item_pos(it)
    local okp, x, y, z = pcall(function() return dfhack.items.getPosition(it) end)
    if okp and type(x) == 'number' and x >= 0 then return x, y, z end
    if okp and (type(x) == 'userdata' or type(x) == 'table') then
        local okc, cx, cy, cz = pcall(function() return x.x, x.y, x.z end)
        if okc and type(cx) == 'number' and cx >= 0 then return cx, cy, cz end
    end
    if okp then return nil end
    local okq, qx, qy, qz = pcall(function() return it.pos.x, it.pos.y, it.pos.z end)
    if okq and type(qx) == 'number' and qx >= 0 then return qx, qy, qz end
    return nil
end

-- Lying loose on the ground: not in a bin, a barrel, a unit's hands or a building.
function on_ground(it)
    local f = it.flags
    return f.on_ground == true and not (f.in_inventory or f.in_building or f.construction) and true or false
end

-- The item's owner and whether he lives: (unit, alive) or (nil, nil).
function item_owner(it)
    local ok, u = pcall(dfhack.items.getOwner, it)
    if not ok or u == nil then return nil, nil end
    local okd, dead = pcall(function()
        return dfhack.units.isDead(u) or (u.flags2 ~= nil and u.flags2.killed == true)
    end)
    return u, not (okd and dead)
end

-- The fort's race and civ (either nil when the game can't say); third, its
-- group (the site government, plotinfo.group_id), nil when unread.
function fort_race_civ()
    local okr, race = pcall(function() return df.global.plotinfo.race_id end)
    local okc, civ = pcall(function() return df.global.plotinfo.civ_id end)
    local okg, group = pcall(function() return df.global.plotinfo.group_id end)
    return okr and tonumber(race) or nil, okc and tonumber(civ) or nil, okg and tonumber(group) or nil
end

-- The race and civ of the creature a body (or part) was: (race, civ), each nil when unknown.
function corpse_race_civ(it)
    local okr, race = pcall(function() return it.race end)
    local okc, civ = pcall(function()
        local u = df.unit.find(it.unit_id)
        return u and u.civ_id
    end)
    return okr and tonumber(race) or nil, okc and tonumber(civ) or nil
end

-- (0.109.1) One of the fort's: a member of its group, or a dwarf of its civ who is
-- here to stay (a migrant whose link isn't made yet, a resident; DFHack's
-- isResident test): no merchant, diplomat, visitor or forest guest. Fails to false.
function of_the_fort(u)
    local ok, yes = pcall(function()
        if u.civ_id ~= df.global.plotinfo.civ_id then return false end
        local okg, member = pcall(dfhack.units.isOwnGroup, u)
        if okg and member == true then return true end
        local f1, f2 = u.flags1, u.flags2
        return u.race == df.global.plotinfo.race_id and not (f1.merchant or f1.diplomat or f1.forest)
            and not (f2.visitor or f2.visitor_uninvited)
    end)
    return ok and yes == true
end

-- (0.109.1) A merchant or diplomat of the fort's own civ (its caravan).
function own_trader(u)
    local ok, yes = pcall(function()
        return u.civ_id == df.global.plotinfo.civ_id and (u.flags1.merchant or u.flags1.diplomat)
    end)
    return ok and yes == true
end

-- (0.105.51) The links by which a historical figure was one of the fort's
-- (its site government, plotinfo.group_id): a member, an office holder,
-- now or before death.
OWN_LINKS = {MEMBER = true, FORMER_MEMBER = true, POSITION = true, FORMER_POSITION = true}

-- (0.105.51) What the dead one's own record says: 'own' (their historical
-- figure was of the fort's group: DFHack's Units.isOwnGroup test), 'visitor'
-- (a merchant, a diplomat, a visitor or a forest retreat guest, whatever
-- civ: DF buries none of them), or nil when the record says neither (or
-- can't be read).
function corpse_record(it, ctx)
    local okd, u = pcall(function() return df.unit.find(it.unit_id) end)
    u = okd and u or nil
    local hfid
    pcall(function() hfid = u and tonumber(u.hist_figure_id) end)
    if hfid == nil or hfid < 0 then
        pcall(function() hfid = tonumber(it.hist_figure_id) end)
    end
    if ctx.group ~= nil and hfid ~= nil and hfid >= 0 then
        local okh, own = pcall(function()
            local hf = df.historical_figure.find(hfid)
            if not hf then return false end
            for _, l in ipairs(hf.entity_links) do
                if l.entity_id == ctx.group and OWN_LINKS[df.histfig_entity_link_type[l:getType()] or ''] then
                    return true
                end
            end
            return false
        end)
        if okh and own then return 'own' end
    end
    if u then
        local okv, visitor = pcall(function()
            local f1, f2 = u.flags1, u.flags2
            return (f1 and (f1.merchant or f1.diplomat or f1.forest))
                or (f2 and (f2.visitor or f2.visitor_uninvited)) or false
        end)
        if okv and visitor then return 'visitor' end
    end
    return nil
end

-- A body, part or remains (DEAD_KINDS): 'own' (one of the fort's) or
-- 'other'; nil for anything else. (0.105.51) One of the fort's: their
-- record says so (a member of the fort's group, of any race), or else of
-- the fort's race and civ (a civ that can't be read counts as the fort's)
-- and no merchant, diplomat or visitor. A race that can't
-- be read counts as another's. DF buries only its own citizens: E (R3) kept
-- 10 visitors' dwarf bodies rotting indoors for years as "own dead".
function corpse_side(it, kind, ctx)
    if not DEAD_KINDS[kind or ''] then return nil end
    local race, civ = corpse_race_civ(it)
    local rec = corpse_record(it, ctx)
    if rec == 'own' then return 'own' end
    if race == nil or ctx.race == nil or race ~= ctx.race then return 'other' end
    if civ ~= nil and ctx.civ ~= nil and civ ~= ctx.civ then return 'other' end
    if rec == 'visitor' then return 'other' end
    return 'own'
end

-- (r2h6) Was the dead creature somebody's pet? Its unit's PetOwner
-- relationship (DFHack's Units.isPet test), read again on the dead unit.
-- DF buries pets in a tomb that allows them (civzone_tomb_flag no_pets is
-- off by default), so a pet's body waits for its tomb like a citizen's.
-- false when the unit is gone or nothing can be read.
function corpse_was_pet(it)
    local okf, u = pcall(function() return df.unit.find(it.unit_id) end)
    if not okf or u == nil then return false end
    local ok, pet = pcall(function()
        local owner = u.relationship_ids[df.unit_relationship_type.PetOwner]
        return owner ~= nil and owner >= 0
    end)
    if ok then return pet == true end
    local okp, p = pcall(dfhack.units.isPet, u)
    return okp and p == true
end

-- (0.109.1) DF sets its BURY flag (dead_dwarf) on any thinking creature's body,
-- a wild cougar man's too: C, 18 Timber 251, three killed on the main stair
-- rotted there for a year as "the fort's own dead" (92% unhappy). The flag
-- alone keeps a body unless it is surely a stranger's (stranger_body).
function stranger_body(it, ctx)
    local race, civ = corpse_race_civ(it)
    if race == nil or ctx.race == nil or race == ctx.race then return false end
    if ctx.group == nil or ctx.civ == nil or corpse_record(it, ctx) == 'own' then return false end
    if civ ~= nil then return civ ~= ctx.civ end
    -- his unit gone: a citizen of another race has a historical figure, a wild one none
    local ok, hf = pcall(function() return tonumber(it.hist_figure_id) end)
    return ok and hf ~= nil and hf < 0
end

-- The remains of one of the fort's own (nothing ever dumps or destroys
-- these): the dead_dwarf flag, a body, part or remains corpse_side calls
-- the fort's own, a pet of the fort's civ (DF buries pets), or one whose
-- race, or kind, can't be read.
-- (0.105.51) was the fort's race OR civ: every dwarf's body, a visitor's
-- too, was kept to rot where it lay (E: 'kept own_dead 25', 668 indoor
-- miasma tiles, every citizen had seen a dead body).
-- (r2h6) was also any body of another race of the fort's civ: every tame
-- animal's (they carry the fort's civ), which DF never buries, so none was
-- ever dumped (C, 16 Nov: Miasma 117-126 citizens, SawDeadBody 94-126,
-- miasma_clear 'kept: own_dead 24 / 29'). Only a pet's is kept now.
function fort_remains(it, kind, ctx)
    if it.flags.dead_dwarf and not (DEAD_KINDS[kind or ''] and stranger_body(it, ctx)) then return true end
    if kind == nil then return true end         -- can't tell what it is: kept
    if not DEAD_KINDS[kind] then return false end
    local race, civ = corpse_race_civ(it)
    if race == nil then return true end
    if corpse_side(it, kind, ctx) == 'own' then return true end
    return civ ~= nil and ctx.civ ~= nil and civ == ctx.civ and corpse_record(it, ctx) ~= 'visitor'
        and corpse_was_pet(it)
end

-- (0.105.99) A body (or part) the garbage dump may take for DF won't bury
-- it: another's (corpse_side 'other'), a person's (of the fort's race, or
-- with a historical figure: an animal's carcass is the butcher's and the
-- refuse haulers'), and not the fort's own remains. DF sets dead_dwarf on
-- every dwarf's body, a visitor's of another civ too, and fort_remains
-- keeps all of those: B (24 Nov) counted a visiting marksdwarf of civ 272
-- (the fort's 300) loose in the dead report while dump_bodies kept him, so
-- burial_others asked and was refused 44 times in 2 hours. The flag alone
-- keeps a body now only while its record or its civ doesn't say another's.
-- The dead report (dead.why.not_ours_dumpable) and dump_bodies both ask this.
function dumpable_other_body(it, kind, ctx)
    if corpse_side(it, kind, ctx) ~= 'other' then return false end
    -- (0.112, B 257) a stranger's bone, shell or hair the moods may want: ai-bodies takes it off the dump list, so it was
    -- marked and unmarked by turns, 21 times in nine months, and never carried anywhere
    if kind == 'CORPSEPIECE' then
        local okk, keep = pcall(function() return reqscript('ai-bodies').keep_part(it, kind, ctx) end)
        if okk and keep == true then return false end
    end
    local okp, person = pcall(function()
        if ctx.race ~= nil and tonumber(it.race) == ctx.race then return true end
        if it.flags.dead_dwarf then return true end          -- (0.109.1) a thinking creature's, wild or not
        local hf = tonumber(it.hist_figure_id)
        return hf ~= nil and hf >= 0
    end)
    if not (okp and person) then return false end
    if not fort_remains(it, kind, ctx) then return true end
    if not it.flags.dead_dwarf then return false end
    local race, civ = corpse_race_civ(it)
    if race == nil then return false end
    local rec = corpse_record(it, ctx)
    if rec == 'own' then return false end
    local same_civ = civ ~= nil and ctx.civ ~= nil and civ == ctx.civ
    if rec ~= 'visitor' and (civ == nil or ctx.civ == nil or same_civ) then return false end
    if same_civ and corpse_was_pet(it) then return false end
    return true
end

-- The context forbidden_reason reads: the cistern's tiles, the fort's race
-- and civ, and the caller's own tests for a dump zone's tile and a
-- stockpile's (opts.in_dump(x, y, z), opts.in_stockpile(x, y, z)). The other
-- races' bodies are found on the first need (one pass over the bodies).
function forbid_context(opts)
    opts = opts or {}
    local ctx = {cistern = cistern_tiles(), in_dump = opts.in_dump, in_stockpile = opts.in_stockpile}
    ctx.race, ctx.civ, ctx.group = fort_race_civ()
    return ctx
end

-- The bodies and parts in the game: a list (items.other's, else the whole list filtered).
local function corpse_items()
    local out = {}
    local ok = pcall(function()
        local other = df.global.world.items.other
        for _, name in ipairs({'CORPSE', 'CORPSEPIECE'}) do
            for _, it in ipairs(other[name]) do table.insert(out, it) end
        end
    end)
    if ok then return out end
    out = {}
    pcall(function()
        for _, it in ipairs(df.global.world.items.all) do
            if CORPSE_KINDS[item_kind(it) or ''] then table.insert(out, it) end
        end
    end)
    return out
end

-- The tiles where another's body or part lies on the ground ("x,y,z" = true), once a context.
function other_corpse_tiles(ctx)
    if ctx.corpse_tiles then return ctx.corpse_tiles end
    local set = {}
    for _, it in ipairs(corpse_items()) do
        pcall(function()
            local f = it.flags
            if f.removed or f.garbage_collect or not on_ground(it) then return end
            if corpse_side(it, item_kind(it) or 'CORPSE', ctx) ~= 'other' then return end
            local x, y, z = item_pos(it)
            if x then set[tkey(x, y, z)] = true end
        end)
    end
    ctx.corpse_tiles = set
    return set
end

-- Within the 3x3 round another's body?
function near_other_corpse(ctx, x, y, z)
    local set = other_corpse_tiles(ctx)
    if next(set) == nil then return false end
    for dx = -1, 1 do
        for dy = -1, 1 do
            if set[tkey(x + dx, y + dy, z)] then return true end
        end
    end
    return false
end

-- Not made here: DF's own flag (`foreign`: a trader's, a migrant's, an invader's), or another race's work.
function from_outside(it, ctx)
    local ok, yes = pcall(function() return it.flags.foreign == true end)
    if ok and yes then return true end
    local okr, r = pcall(function() return it.maker_race end)
    return okr and type(r) == 'number' and r >= 0 and ctx.race ~= nil and r ~= ctx.race
end

-- Why the item is forbidden (see above): reason, corpse side ('own',
-- 'other' or nil). kind and x, y, z are read from the item when not given.
function forbidden_reason(it, ctx, kind, x, y, z)
    local f = it.flags
    kind = kind or item_kind(it)
    local corpse = corpse_side(it, kind, ctx)
    if not f.forbid then return 'free', corpse end
    if x == nil then x, y, z = item_pos(it) end
    if x and ctx.cistern[tkey(x, y, z)] then return 'ai', corpse end
    if x and ctx.in_dump and ctx.in_dump(x, y, z) then return 'dumped', corpse end
    if f.dead_dwarf and not (corpse == 'other' and stranger_body(it, ctx)) then return 'own_dead', corpse end
    if f.owned then
        local u, alive = item_owner(it)
        if u ~= nil and not alive then return 'own_dead', corpse end
    end
    if corpse == 'own' then return 'own_dead', corpse end
    if corpse == 'other' then return 'other_dead', corpse end
    -- (0.118u) a soldier's own piece that ai-gear-far keeps back out there is no dead enemy's: it could be marked to be melted
    if ctx.kept_far == nil then ctx.kept_far = site_get('ai-overseer/gear-far', {}).ids or {} end
    if ctx.kept_far[tostring(it.id)] then return 'ai', nil end
    local ground = x ~= nil and on_ground(it)
    if ground and DEAD_GEAR[kind or ''] and near_other_corpse(ctx, x, y, z) then return 'other_dead', nil end
    if ground and kind == 'AMMO' and not (ctx.in_stockpile and ctx.in_stockpile(x, y, z)) then
        return 'used_ammo', nil
    end
    -- (0.118q) the dead one has rotted (the AI crumbles them itself), its gear still lies there: B, 257-259, census to census
    -- 1,350 went from other_dead to unknown in one step, none forbidden or let go, and nobody touched them again
    if ground and DEAD_GEAR[kind or ''] and ctx.in_stockpile and from_outside(it, ctx) and not ctx.in_stockpile(x, y, z) then
        return 'other_dead', nil
    end
    return 'unknown', nil
end

-- --- (0.106 speed) the report's repeated reads -------------------------------------
--
-- What every module's reads of the save and the items share, so a full report
-- costs less and says the same: the save's records decoded once per text
-- (site_get, site_put above wrapped), an item's flags read once (item_unfree
-- wrapped), the buildings sorted by type once a report, and the report's sliced
-- walks on smaller slices.

-- The one switch: false = every read as before 0.106. A game starts with it off;
-- the brain turns it on (speed_on and speed_reads, by the speed_tuning action). Counters for the report's `speed` section.
SPEED_ON = SPEED_ON == true
SPEED_N = SPEED_N or {decoded = 0, kept = 0, saved = 0, same = 0}

-- --- the save's records --------------------------------------------------------------
--
-- getSiteData decodes the record's JSON at each call, and a report asks for
-- some of them many times. The decoded table is kept with the text it came
-- from: the same text gives a copy of it, any other text is decoded again
-- (so a save by anyone, or another fort loaded, is always seen).

SITE_KEPT = {}                -- key -> {raw, data}
SITE_KEPT_MAX = 200           -- keys; past it the table starts afresh

local function site_raw(key)
    if not SPEED_ON then return nil end
    local ok, raw = pcall(function()
        local f = dfhack.persistent.getSiteDataString
        return type(f) == 'function' and f(key) or nil
    end)
    if ok and type(raw) == 'string' and raw ~= '' then return raw end
    return nil
end

local plain_put = site_put

-- (0.116) A change the game holds already (a tile marked, a hatch pulled) whose record could not be written:
-- site_put(key, value, true) keeps the record here, site_get gives it to whoever reads next, so it is in the next save by
-- anybody. A later put that is written ends it. Without `true` a failed put leaves nothing: that caller takes back
-- what it did. Any later put that is written, of whatever key, writes the kept ones too (`site_flush`): a key nobody saves
-- again would be lost with the map. A value that is no JSON is never kept (every later save would fail with it). Gone with the map.
SITE_HELD = SITE_HELD or {}
function site_held(key) return SITE_HELD[key] ~= nil end
local FLUSH_SKIP = 0                 -- (after a try in vain so many puts go by before the next)
local function site_flush()
    if next(SITE_HELD) == nil then return end
    if FLUSH_SKIP > 0 then FLUSH_SKIP = FLUSH_SKIP - 1 return end
    for key, value in pairs(SITE_HELD) do
        SITE_KEPT[key] = nil
        if plain_put(key, value) then SITE_HELD[key] = nil else FLUSH_SKIP = 20 end      -- (clearing a field in a walk is allowed)
    end
end
local function writable(value)
    local ok, json = pcall(require, 'json')
    return not ok or type(json) ~= 'table' or pcall(json.encode, value)
end
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-util-site-held'] = function(sc) if sc == SC_MAP_UNLOADED then SITE_HELD = {} end end
end

-- Also say whether the read succeeded. Held writes and valid missing keys count as readable.
function site_get_status(key, default)
    if SITE_HELD[key] ~= nil then return deep_copy(SITE_HELD[key]), true end
    local raw = site_raw(key)
    if not raw then return plain_get(key, default) end
    local c = SITE_KEPT[key]
    if c and c.raw == raw then
        SPEED_N.kept = SPEED_N.kept + 1
        return deep_copy(c.data), true
    end
    SPEED_N.decoded = SPEED_N.decoded + 1
    local d, read = plain_get(key, default)
    -- a table that is the default itself (nothing there, unreadable) is never kept
    if type(d) == 'table' and d ~= default then
        local n = 0
        for _ in pairs(SITE_KEPT) do n = n + 1 end
        if n >= SITE_KEPT_MAX then SITE_KEPT = {} end
        SITE_KEPT[key] = {raw = raw, data = deep_copy(d)}
    else
        SITE_KEPT[key] = nil
    end
    return d, read and (type(default) ~= 'table' or d ~= default)
end

function site_get(key, default)
    local value = site_get_status(key, default)
    return value
end

-- the same record all the way down: values, number kinds (1 and 1.0 are
-- written differently) and the marks that tell [] from {}
local function same_record(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then
        return a == b and math.type(a) == math.type(b)
    end
    if getmetatable(a) ~= getmetatable(b) then return false end
    for k, v in pairs(a) do
        if not same_record(v, b[k]) then return false end
    end
    for k in pairs(b) do
        if a[k] == nil then return false end
    end
    return true
end

-- A record saved unchanged is not written again (several sections save their
-- state every report): only when the save still holds the text it was read from.
function site_put(key, value, keep)
    local c = SPEED_ON and SITE_KEPT[key] or nil
    if c and type(value) == 'table' and site_raw(key) == c.raw then
        local ok, same = pcall(same_record, value, c.data)
        if ok and same then
            SPEED_N.same = SPEED_N.same + 1
            SITE_HELD[key] = nil
            site_flush()
            return true
        end
    end
    SPEED_N.saved = SPEED_N.saved + 1
    SITE_KEPT[key] = nil
    local ok, err = plain_put(key, value)
    if ok then SITE_HELD[key] = nil site_flush() return true end
    if keep and writable(value) then SITE_HELD[key] = deep_copy(value) end
    return false, err
end

-- --- an item's flags -----------------------------------------------------------------

-- The item flags as one number, or nil when it can't be had that way (a test's
-- table): each flag asked by name is a call into the game, the word is one.
function flags_word(f)
    if type(f) ~= 'userdata' then return nil end
    local ok, w = pcall(function() return f.whole end)
    return ok and math.type(w) == 'integer' and w or nil
end

-- What `read(flags)` says of an item's flags, asked once per distinct word.
-- kept: a table the caller keeps for this one `read` (flags alone may decide it).
function by_flags(kept, f, read)
    local w = SPEED_ON and flags_word(f) or nil
    if not w then return read(f) end
    local v = kept[w]
    if v == nil then
        v = read(f)
        kept[w] = v
    end
    return v
end

-- The names of UNFREE an item has, in checking order, and in_inventory
local function unfree_flags(f)
    local out = {}
    for _, row in ipairs(UNFREE) do
        if f[row[1]] then out[#out + 1] = row end
    end
    out.carried = f.in_inventory and true or false
    return out
end
local UNFREE_MEMO, UNFREE_OF = {}, nil

local plain_unfree = item_unfree

function item_unfree(it, allow)
    local f = it.flags
    if not SPEED_ON or not flags_word(f) then return plain_unfree(it, allow) end
    if UNFREE_OF ~= UNFREE then UNFREE_MEMO, UNFREE_OF = {}, UNFREE end
    local has = by_flags(UNFREE_MEMO, f, unfree_flags)
    for i = 1, #has do
        local row = has[i]
        if not (allow and allow[row[1]]) then return row[1], row[2] end
    end
    if has.carried and not (allow and allow.held) then
        local ok, u = pcall(dfhack.items.getHolderUnit, it)
        if ok and u ~= nil then return 'held', 'carried' end
    end
    return nil
end

-- --- walks shared by a report --------------------------------------------------------

-- The fort's buildings of one type (a df.building_type number), in the game's
-- order: buildings.all walked, and each one's type asked, once a report.
-- (0.116) Outside a report nothing is kept: only that type is gathered.
function buildings_of(btype)
    if not REPORT_CTX then
        local out = {}
        for _, b in ipairs(df.global.world.buildings.all) do if b:getType() == btype then out[#out + 1] = b end end
        return out
    end
    local by = report_memo('buildings_by_type', function()
        local t = {}
        for _, b in ipairs(df.global.world.buildings.all) do
            local k = b:getType()
            local l = t[k]
            if not l then l = {}; t[k] = l end
            l[#l + 1] = b
        end
        return t
    end)
    return by[btype] or {}
end

-- --- the report's sliced walks -------------------------------------------------------
--
-- Each of these walks took its own slice every report, whatever the others
-- took: up to 210 ms together. The passes are the same, each over more
-- reports; the first pass on a map is still walked whole, and the cavern
-- columns near the dwarves are read every report outside the slice.
-- {module, its budget's name, ms a report}: only ever lowered.
PACE = {
    {'ai-util', 'HAZARD_SLICE_MS', 15},          -- was 30: the uncovered adamantine
    {'ai-cavern-scan', 'SCAN_MS', 20},           -- was 30
    {'ai-cleanup', 'BUDGET_MS', 24},             -- was 40: ages counted in seasons
    {'ai-forestry', 'CENSUS_SLICE_MS', 20},      -- was 50
    {'ai-industry', 'SLICE_MS', 40},             -- was 60
}
PACE_WAS = PACE_WAS or {}     -- 'module.name' -> its own budget (kept when this file is loaded again)

function pace_slices()
    for _, p in ipairs(PACE) do
        pcall(function()
            local M = p[1] == 'ai-util' and _ENV or reqscript(p[1])
            local id, now = p[1] .. '.' .. p[2], M[p[2]]
            if type(now) ~= 'number' then return end
            if SPEED_ON and now > p[3] and now <= 100 then     -- (over 100: set by hand, a test or a probe)
                PACE_WAS[id] = now
                M[p[2]] = p[3]
            elseif not SPEED_ON and PACE_WAS[id] and now == p[3] then
                M[p[2]] = PACE_WAS[id]
            end
        end)
    end
end

-- on or off; off puts every budget back and forgets what was kept
function speed_set(on)
    SPEED_ON = on == true
    SITE_KEPT = {}
    pace_slices()
    return SPEED_ON
end

---------------------------------------------------------------------------
-- (r9) The rest of ai-util lives in parts beside this file
-- (ai-util-<part>.lua): dig (the dig guard and the deep hazard walk), flows
-- (the flows walked once a report), doors (doors, hatches and the walk map;
-- module_flags_reset) and helpers (r6 c1: report_citizens, now_tick,
-- name_of, enum_name and their variants). Each runs in this module's own environment, so its names
-- stay reqscript('ai-util').name for every module, and a test's swap
-- (U.abs_tick = ...) reaches every part. No file-scope local crosses a cut:
-- nothing is handed on. DFHack reloads a module when its own file changes: a
-- change to a part alone is picked up once ai-util.lua is touched too, or the
-- game restarts.
---------------------------------------------------------------------------

PARTS = {'dig', 'flows', 'doors', 'helpers'}
-- each part marks the version it came with (the bridge's `version` lists one
-- that differs from BRIDGE_VERSION); started afresh at each load, so a part
-- that failed to load shows as unmarked
PART_VERSIONS = {['ai-util'] = '0.110.0'}   -- (0.105.26) bumped with BRIDGE_VERSION

local function part_path(name)
    local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
    if dir then
        local f = io.open(dir .. name .. '.lua', 'r')
        if f then f:close() return dir .. name .. '.lua' end
    end
    return dfhack.findScript and dfhack.findScript(name) or nil
end

-- a test that loads this file from its text (not from a file) hands the
-- parts' texts in PART_SOURCES (tests/lua_modules_util.py); nil in the game
for _, part in ipairs(PARTS) do
    local name = 'ai-util-' .. part
    local src = type(PART_SOURCES) == 'table' and PART_SOURCES[name] or nil
    if src then
        assert(load(src, name, 't', _ENV))()
    else
        local path = part_path(name)
        if not path then error('ai-util: ' .. name .. '.lua is missing (it goes beside ai-util.lua)') end
        assert(loadfile(path, 't', _ENV))()
    end
end
