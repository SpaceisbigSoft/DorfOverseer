-- (0.105.27) Disposal: the forbidden things lying about, and what the AI
-- does with them, the DF way first. The player (all six forts) saw lock
-- symbols everywhere and nothing that ever cleared them away.
--
-- Who forbids items: the game, by its standing orders (used ammo, dead
-- others' things, dead citizens' things), and everything it dumps lands
-- forbidden. The AI forbids only what lies on its cistern's tiles, just
-- before the flood. The forbid flag doesn't say who set it, so an item that
-- matches none of the game's reasons counts as the player's ('unknown') and
-- is left alone unless the player said otherwise (player_items).
--
-- What this module does (the bridge's actions of the same names):
--   unforbid_items   the useful things let go, so the haulers store them;
--   mark_melt        worn or enemy metal gear lying loose marked for melting (the bridge
--                    adds a smelter work order: DF 50 doesn't make the job by
--                    itself, the DF wiki's Melt page: "the job order will
--                    still need to be made at a smelter");
--   mark_dump        junk (worn clothes and rags, rotten food, non-metal enemy
--                    junk) marked for the garbage dump;
--   empty_dump       what dumping left (forbidden) in the dump zones removed (dfhack.items.remove,
--                    as DFHack's clear-webs and invader-item-destroyer do);
--   set_standing_orders  DF's own standing orders on refuse, dumping and forbidding;
--   report           the `disposal` report section.
--
-- Never touched, by any of them: an item within 20 tiles of a danger (the
-- shared ai-util check), any item while a siege is on, one in a cavern while
-- the AI's cavern seal holds, one on the cistern's tiles, an artifact, one
-- owned by a living dwarf, and one whose reason is 'unknown' (unless
-- player_items). Nor what a job holds, what a unit carries, a building's or a
-- construction's part, a trader's or an enemy's (hostile), one on fire or
-- encased, nor evidence of a murder.
--
-- Cost: each call walks the item lists of the kinds it acts on once
-- (df.global.world.items.other[TYPE]) and stops at `max`; the dump zones are
-- read through their map blocks, never the whole item list.
--@ module = true

local U = reqscript('ai-util')      -- (13c) helpers shared by the modules

MAX_CAP = 500                -- items changed a call at most (the bridge's DISPOSAL_MAX and the brain's
                             -- planner_config DISPOSAL_ACTION_MAX are the same 500; a test checks)
SIEGE_MIN_INVADERS = 3       -- live invaders on the map that make a siege (a lone thief is a danger, not a siege)
MELT_ORDER_MAX = 20          -- a melt work order's amount at most
STATE_THREATS = 'ai-overseer/threats'

REASONS = {'own_dead', 'used_ammo', 'other_dead', 'dumped', 'ai', 'unknown'}

-- The kinds each action walks. Kinds the game doesn't know are skipped.
GEAR = {'WEAPON', 'ARMOR', 'HELM', 'GLOVES', 'SHOES', 'PANTS', 'SHIELD', 'AMMO'}
CLOTHES = {'ARMOR', 'HELM', 'GLOVES', 'SHOES', 'PANTS'}
USEFUL = {'WEAPON', 'ARMOR', 'HELM', 'GLOVES', 'SHOES', 'PANTS', 'SHIELD', 'AMMO', 'QUIVER', 'BACKPACK',
          'FLASK', 'GOBLET', 'CLOTH', 'THREAD', 'SKIN_TANNED', 'ROUGH', 'SMALLGEM', 'GEM', 'COIN', 'BAR',
          'CRAFTS', 'AMULET', 'BRACELET', 'EARRING', 'RING', 'CROWN', 'FIGURINE', 'SCEPTER', 'INSTRUMENT',
          'TOOL', 'TRAPCOMP', 'BOX', 'BARREL', 'BIN', 'BUCKET', 'BLOCKS'}
JUNK = {'ARMOR', 'HELM', 'GLOVES', 'SHOES', 'PANTS', 'CLOTH', 'WEAPON', 'SHIELD', 'AMMO', 'QUIVER',
        'BACKPACK', 'FLASK'}
ROTS = {'MEAT', 'FISH', 'FISH_RAW', 'FOOD', 'PLANT', 'PLANT_GROWTH', 'CHEESE', 'EGG'}
ENEMY_JUNK = {WEAPON = true, SHIELD = true, AMMO = true, QUIVER = true, BACKPACK = true, FLASK = true,
              ARMOR = true, HELM = true, GLOVES = true, SHOES = true, PANTS = true}
IS_CLOTHES = {ARMOR = true, HELM = true, GLOVES = true, SHOES = true, PANTS = true, CLOTH = true}

-- Flags that put an item out of reach for good (item_unfree's list, less the
-- ones these actions judge themselves: forbid, dump, owned, artifact, a dead
-- dwarf's, rotten)
local ALLOW = {forbid = true, dump = true, owned = true, artifact = true, dead_dwarf = true, rotten = true}

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

local function items_of(name)
    local ok, v = pcall(function() return df.global.world.items.other[name] end)
    return ok and v or nil
end

-- ---------------------------------------------------------------------------
-- What holds now: the siege, the cavern seal, the dump zones, the smelters
-- ---------------------------------------------------------------------------

-- {on, invaders}: live, free invaders on the map now.
function siege_state()
    local n = 0
    local okl, active = pcall(function() return df.global.world.units.active end)
    for _, u in ipairs(okl and active or {}) do
        local ok, yes = pcall(function()
            local Un = dfhack.units
            local f1 = u.flags1
            if f1 and (f1.caged or f1.chained) then return false end
            return Un.isInvader(u) and not Un.isDead(u) and (Un.isActive == nil or Un.isActive(u))
        end)
        if ok and yes then n = n + 1 end
    end
    return {on = n >= SIEGE_MIN_INVADERS, invaders = n}
end

-- The cavern layers the AI's seal holds now (ai-threats' record): how many.
function sealed_caverns()
    local d = U.site_get(STATE_THREATS, {})
    local n = 0
    for _, rec in pairs(type(d.sealed) == 'table' and d.sealed or {}) do
        if type(rec) == 'table' then n = n + 1 end
    end
    return n
end

-- A cavern tile: the same test as ai-threats' cavern_citizens.
local function cavern_tile(x, y, z)
    local ok, cave = pcall(function()
        local des = dfhack.maps.getTileFlags(x, y, z)
        return des and (des.feature_global or des.feature_local) and true or false
    end)
    return ok and cave
end

local function outside_tile(x, y, z)
    local ok, out = pcall(function()
        local des = dfhack.maps.getTileFlags(x, y, z)
        return des and des.outside and true or false
    end)
    return ok and out
end

local function dump_type()
    local ok, t = pcall(function() return df.civzone_type.Dump end)
    if ok and t ~= nil then return t end
    ok, t = pcall(function() return df.civzone_type.GarbageDump end)
    return ok and t or nil
end

local function zones()
    local ok, v = pcall(function() return df.global.world.buildings.other.ANY_ZONE end)
    if ok and v then return v end
    return df.global.world.buildings.all
end

-- Every garbage dump zone: {id, x1, y1, x2, y2, z, x, y, inside, b}.
function dump_zones()
    local want = dump_type()
    local out = {}
    if want == nil then return out end
    for _, b in ipairs(zones()) do
        local ok, row = pcall(function()
            if b.type ~= want then return nil end
            local okt, t = pcall(function() return b:getType() end)
            if okt and df.building_type and df.building_type.Civzone ~= nil and t ~= df.building_type.Civzone then
                return nil
            end
            local cx, cy = (b.x1 + b.x2) // 2, (b.y1 + b.y2) // 2
            return {id = b.id, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, x = cx, y = cy,
                    inside = not outside_tile(cx, cy, b.z), b = b}
        end)
        if ok and row then table.insert(out, row) end
    end
    return out
end

local function zone_has(zn, x, y, z)
    if z ~= zn.z or x < zn.x1 or x > zn.x2 or y < zn.y1 or y > zn.y2 then return false end
    local ok, yes = pcall(dfhack.buildings.containsTile, zn.b, x, y)
    if ok and yes ~= nil then return yes and true or false end
    return true
end

local function in_dump(dumps, x, y, z)
    for _, zn in ipairs(dumps) do
        if zone_has(zn, x, y, z) then return zn end
    end
    return nil
end

-- A map block's item ids, copied first: fn may remove an item (empty_dump's
-- dfhack.items.remove takes it out of block.items) and DFHack's vector
-- iterator then reads past the shrunk end. F (24 Nov 22:59, 23:26):
-- "ai-disposal.lua:177: Cannot iterate field vector<int32_t>.91: index out
-- of bounds", empty_dump refused with 174 and 205 items in the dump.
local function block_ids(block)
    local ids = {}
    pcall(function() for _, id in ipairs(block.items) do ids[#ids + 1] = id end end)
    return ids
end

-- The items lying in one dump zone, read through its map blocks (one block
-- of 16x16 tiles at a time): calls fn(it) for each, stops when fn returns false.
local function zone_items(zn, fn)
    local seen = {}
    for bx = zn.x1 - zn.x1 % 16, zn.x2, 16 do
        for by = zn.y1 - zn.y1 % 16, zn.y2, 16 do
            local ok, block = pcall(dfhack.maps.getTileBlock, math.max(bx, zn.x1), math.max(by, zn.y1), zn.z)
            if ok and block then
                for _, id in ipairs(block_ids(block)) do
                    if not seen[id] then
                        seen[id] = true
                        local it = df.item.find(id)
                        if it and it.flags.on_ground and not (it.flags.removed or it.flags.garbage_collect)
                                and zone_has(zn, it.pos.x, it.pos.y, it.pos.z) then
                            if fn(it) == false then return false end
                        end
                    end
                end
            end
        end
    end
    return true
end

-- ---------------------------------------------------------------------------
-- (item8) Beside a dump zone: what DF dumped and left next to the zone.
-- B (24 Nov 22:23): zone 228 (3x3 at x99-101 y157-159, level 170) held no
-- item while 107 lay on the ramp just below its corner (x98 y156, level 169)
-- and 26 on three more ramps there, all outside every zone and stockpile.
-- A dwarf on a ramp a level below a dump tile is next to it, and the
-- DumpItem job ends there: 25 of 31 such jobs were gone two minutes later
-- with no item moved, and the 37 bodies burial_others had unforbidden and
-- marked lay forbidden and unmarked again (what DF dumps lands forbidden),
-- so it marked them again every cooldown (24-37 bodies a time). Earlier:
-- "cancels Dump item: Drop-off inaccessible" (10 in the reports).
-- ---------------------------------------------------------------------------
NEAR_TILES = 2       -- how far across from a dump zone's tiles, on its level and the one below
-- the refuse kinds taken beside a dump (never the fort's stock: no bar, log or stone)
BODY_KINDS = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
NEAR_KINDS = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
for _, k in ipairs(JUNK) do NEAR_KINDS[k] = true end
for _, k in ipairs(ROTS) do NEAR_KINDS[k] = true end

local function shape_at(x, y, z)
    local ok, s = pcall(function()
        return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape]
    end)
    return ok and s or nil
end

-- The tiles of the ring round the zone (its box) where a dwarf may stand a
-- level off it, next to a dump tile: a ramp on the zone's level (its top is
-- above) or one a level below. 0: a flat dump.
function ramp_edge(zn)
    local n = 0
    for x = zn.x1 - 1, zn.x2 + 1 do
        for y = zn.y1 - 1, zn.y2 + 1 do
            if (x < zn.x1 or x > zn.x2 or y < zn.y1 or y > zn.y2)
                    and (shape_at(x, y, zn.z) == 'RAMP' or shape_at(x, y, zn.z - 1) == 'RAMP') then
                n = n + 1
            end
        end
    end
    return n
end

local function off_zones(x, y, z)
    local ok, yes = pcall(function()
        for _ in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {}) do return false end
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        return not (b and b:getType() == df.building_type.Stockpile)
    end)
    return ok and yes ~= false
end

-- Beside the zone: within NEAR_TILES of its box, on its level or the one
-- below, off its tiles and off every other zone and stockpile.
local function beside_zone(zn, x, y, z)
    if z ~= zn.z and z ~= zn.z - 1 then return false end
    if x < zn.x1 - NEAR_TILES or x > zn.x2 + NEAR_TILES or y < zn.y1 - NEAR_TILES or y > zn.y2 + NEAR_TILES then
        return false
    end
    return off_zones(x, y, z)
end

-- The dump zone a tile lies beside, or nil (dumps: dump_zones(), read once by the caller).
function beside_dump(dumps, x, y, z)
    if x == nil then return nil end
    for _, zn in ipairs(dumps or {}) do
        if beside_zone(zn, x, y, z) then return zn end
    end
    return nil
end

-- The dump zone a tile lies beside when that zone's edge is a ramp's
-- (ramp_edge > 0), or nil: what lies there DF has dumped already and would
-- only leave there again, so neither burial_others nor the junk marking
-- marks it (the dead report's why.not_ours_beside counts the bodies by this
-- too). edges: the caller's cache {zone id = ramp_edge}.
function left_beside(dumps, x, y, z, edges)
    local zn = beside_dump(dumps, x, y, z)
    if not zn then return nil end
    edges = edges or {}
    if edges[zn.id] == nil then
        local ok, n = pcall(ramp_edge, zn)
        edges[zn.id] = ok and n or 0
    end
    return edges[zn.id] > 0 and zn or nil
end

-- The items lying beside one dump zone (on the ground), read through its
-- map blocks: fn(it) for each, stops when fn returns false.
function near_items(zn, fn)
    local seen, tiles = {}, {}
    local x1, x2, y1, y2 = zn.x1 - NEAR_TILES, zn.x2 + NEAR_TILES, zn.y1 - NEAR_TILES, zn.y2 + NEAR_TILES
    for _, z in ipairs({zn.z, zn.z - 1}) do
        for bx = x1 - x1 % 16, x2, 16 do
            for by = y1 - y1 % 16, y2, 16 do
                local ok, block = pcall(dfhack.maps.getTileBlock, math.max(bx, x1), math.max(by, y1), z)
                if ok and block then
                    for _, id in ipairs(block_ids(block)) do
                        if not seen[id] then
                            seen[id] = true
                            local it = df.item.find(id)
                            if it and it.flags.on_ground and not (it.flags.removed or it.flags.garbage_collect) then
                                local p = it.pos
                                local k = key(p.x, p.y, p.z)
                                if tiles[k] == nil then tiles[k] = beside_zone(zn, p.x, p.y, p.z) end
                                if tiles[k] and fn(it) == false then return false end
                            end
                        end
                    end
                end
            end
        end
    end
    return true
end

local function built(b)
    local ok, yes = pcall(function() return b:getBuildStage() >= b:getMaxBuildStage() end)
    return not ok or yes
end

-- {smelters, magma_smelters}: built ones.
function smelters()
    local s, m = 0, 0
    local list
    local ok, v = pcall(function() return df.global.world.buildings.other.FURNACE_ANY end)
    list = ok and v or df.global.world.buildings.all
    for _, b in ipairs(list) do
        pcall(function()
            local t = b.type
            if t == df.furnace_type.Smelter and built(b) then s = s + 1
            elseif t == df.furnace_type.MagmaSmelter and built(b) then m = m + 1 end
        end)
    end
    return s, m
end

-- The id of a melt work order with jobs left, or nil.
function melt_order()
    local found
    pcall(function()
        for _, o in ipairs(df.global.world.manager_orders.all) do
            if o.job_type == df.job_type.MeltMetalObject and (o.amount_left or 1) > 0 then
                found = o.id
                return
            end
        end
    end)
    return found
end

-- ---------------------------------------------------------------------------
-- An item's reason, and what keeps it from these actions
-- ---------------------------------------------------------------------------

-- What every action reads once: the dangers, the siege, the seal, the
-- dumps, and the shared classifier's context (ai-util forbid_context: the
-- cistern's tiles, the fort's race and civ, the other races' bodies when
-- first needed), with this module's dump and stockpile tests.
function context(opts)
    opts = opts or {}
    local ctx = U.forbid_context()
    ctx.spots, ctx.siege, ctx.sealed = U.danger_spots(), siege_state(), sealed_caverns() > 0
    ctx.dumps, ctx.player_items = dump_zones(), opts.player_items == true
    ctx.edges = {}      -- (item8) {zone id = ramp_edge}, read on the first need (left_beside)
    ctx.in_dump = function(x, y, z) return in_dump(ctx.dumps, x, y, z) ~= nil end
    ctx.in_stockpile = function(x, y, z) return in_stockpile(ctx, x, y, z) end
    return ctx
end

-- The stockpiles' boxes by level (read once a call, for used ammo).
local function stockpiles(ctx)
    if ctx.piles then return ctx.piles end
    local by = {}
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.STOCKPILE) do
            pcall(function()
                by[b.z] = by[b.z] or {}
                table.insert(by[b.z], b)
            end)
        end
    end)
    ctx.piles = by
    return by
end

function in_stockpile(ctx, x, y, z)
    for _, b in ipairs(stockpiles(ctx)[z] or {}) do
        if x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then
            local ok, yes = pcall(dfhack.buildings.containsTile, b, x, y)
            if not ok or yes == nil or yes then return true end
        end
    end
    return false
end

-- Why a forbidden item is forbidden ('free' when it isn't): the one
-- classifier the census uses too (ai-util forbidden_reason).
function reason_of(it, kind, x, y, z, ctx)
    return (U.forbidden_reason(it, ctx, kind, x, y, z))
end

-- nil if the item may be touched, else why not (a word): what no action
-- touches (a job's, a unit's, a building's...), then the masks.
function blocked(it, x, y, z, reason, ctx)
    local why = U.item_unfree(it, ALLOW)
    if why then return why == 'held' and 'held' or 'busy' end
    if x == nil then return 'off_map' end
    local f = it.flags
    if f.artifact then return 'artifact' end
    if f.owned then
        local u, alive = U.item_owner(it)
        if u == nil or alive then return 'owned' end
    end
    if ctx.cistern[key(x, y, z)] then return 'cistern' end
    if U.near_danger(ctx.spots, x, y, z) then return 'danger' end
    if ctx.sealed and cavern_tile(x, y, z) then return 'cavern' end
    if reason == 'unknown' and not ctx.player_items then return 'unknown' end
    if ctx.put_by == nil then                    -- (0.118) silk and glass put by for a mood: forbidden, and ours
        local ok, ids = pcall(function() return reqscript('ai-mood-keep').ids() end)
        ctx.put_by = ok and type(ids) == 'table' and ids or {}
    end
    -- (0.118h) put by for a mood, and a mood asks: "released 0" 131 times, three went mad for want of the silk that lay there
    if reason ~= 'mood' and f.forbid and (ctx.put_by[it.id] or ctx.put_by[tostring(it.id)]) then return 'put_by' end
    return nil
end

local function position(it)
    local ok, x, y, z = pcall(dfhack.items.getPosition, it)
    if ok and type(x) == 'number' and x >= 0 then return x, y, z end
    return nil
end

local function is_metal(it)
    local ok, yes = pcall(function()
        local mi = dfhack.matinfo.decode(it)
        return mi and mi.material and mi.material.flags.IS_METAL and true or false
    end)
    return ok and yes
end

local function quality(it)
    local ok, q = pcall(function() return it:getQuality() end)
    return ok and tonumber(q) or 0
end

local function wear(it)
    local ok, w = pcall(function() return it.wear end)
    return ok and tonumber(w) or 0
end

-- The squads' assigned gear (the uniforms' items), by id.
local function assigned_ids()
    local set = {}
    pcall(function()
        for _, v in pairs(df.global.plotinfo.equipment.items_assigned) do
            pcall(function() for _, id in ipairs(v) do set[id] = true end end)
        end
    end)
    return set
end

local function set_of(list, default)
    local out = {}
    for _, r in ipairs(type(list) == 'table' and #list > 0 and list or default) do out[r] = true end
    return out
end

local function new_result(dry_run)
    return {ok = true, n = 0, skipped = {}, by_reason = {}, by_type = {}, dry_run = dry_run or nil}
end

local function skip(res, why) res.skipped[why] = (res.skipped[why] or 0) + 1 end

local function count(res, reason, kind)
    res.n = res.n + 1
    res.by_reason[reason] = (res.by_reason[reason] or 0) + 1
    res.by_type[kind] = (res.by_type[kind] or 0) + 1
end

-- One pass over each kind in `kinds` (each list once, though a kind be named
-- twice), fn(it, kind) for each item until it returns false.
local function walk(kinds, fn)
    local done = {}
    for _, kind in ipairs(kinds) do
        if not done[kind] then
            done[kind] = true
            local list = items_of(kind)
            for _, it in ipairs(list or {}) do
                if fn(it, kind) == false then return end
            end
        end
    end
end

local function siege_refusal(ctx, what)
    return {ok = false, rejected = true, waiting = true, siege = true, invaders = ctx.siege.invaders,
            error = ('a siege is on (%d invaders on the map): no %s until it is over'):format(ctx.siege.invaders, what)}
end

local function clamp_max(max, default)
    max = math.tointeger(tonumber(max)) or default
    if max < 1 then max = 1 end
    if max > MAX_CAP then max = MAX_CAP end
    return max
end

-- ---------------------------------------------------------------------------
-- The actions
-- ---------------------------------------------------------------------------

-- Forbidden items of the given reasons let go (forbid off), so the haulers
-- store them: only loose ones on the ground, of the useful kinds (no bodies:
-- the burial and refuse rules see to those). opts: reasons (default own_dead,
-- used_ammo, other_dead), max (default 50), player_items ('unknown' is let go
-- only when it is listed and player_items is true). 'dumped' and 'ai' are
-- refused: the dump's would be carried back and dumped again for ever, and
-- the cistern's stay forbidden. field = false (0.118w): not the clothes armies left (ai-field-clothes), which go for good.
function unforbid_items(opts, dry_run)
    opts = opts or {}
    local want = set_of(opts.reasons, {'own_dead', 'used_ammo', 'other_dead'})
    for _, r in ipairs({'dumped', 'ai'}) do
        if want[r] then
            return {ok = false, rejected = true, error = ('unforbid_items: never the %s items'):format(r)}
        end
    end
    local ctx = context(opts)
    if ctx.siege.on then return siege_refusal(ctx, 'unforbidding') end
    local max = clamp_max(opts.max, 50)
    local res = new_result(dry_run)
    local okf, far_off = pcall(function() return reqscript('ai-gear-far').tester(true) end)
    if not okf or type(far_off) ~= 'function' then far_off = function() return false end end
    local left = {}
    if opts.field == false then
        local okl, set = pcall(function() return reqscript('ai-field-clothes').ids(ctx) end)
        if not okl then return {ok = false, error = 'the clothes on the field could not be told apart: nothing let go'} end
        left = set
    end
    walk(USEFUL, function(it, kind)
        local f = it.flags
        if not f.forbid or not U.on_ground(it) then return end
        local x, y, z = position(it)
        local reason = x and reason_of(it, kind, x, y, z, ctx) or 'unknown'
        local why = blocked(it, x, y, z, reason, ctx)
        -- (0.109.1) far outside in a danger: let go, a soldier goes for it (ai-gear-far)
        if not why and far_off(x, y, z) then why = 'danger' end
        if why then skip(res, why); return end
        if not want[reason] then skip(res, 'reason'); return end
        if left[it.id] then skip(res, 'field'); return end
        if not dry_run then it.flags.forbid = false end
        count(res, reason, kind)
        if res.n >= max then res.more = true; return false end
    end)
    res.unforbidden = res.n
    if res.n == 0 and not dry_run then
        res.ok, res.rejected, res.error = false, true, 'no forbidden item of those reasons may be let go now'
    end
    return res
end

-- Is it a tool the fort works with: a pick (mining) or an axe (wood
-- cutting), by its skill or its id? A weapon whose kind can't be read counts
-- as one (kept).
function is_tool(it, kind)
    if kind ~= 'WEAPON' then return false end
    local ok, yes = pcall(function()
        local st = it.subtype
        local js = df.job_skill
        local sk = st.skill_melee
        if sk == js.MINING or sk == js.AXE then return true end
        local id = tostring(st.id or '')
        return id:find('PICK', 1, true) ~= nil or id:find('AXE', 1, true) ~= nil
    end)
    return not ok or yes == true
end

-- Made by another race than the fort's (crafted items record their maker's
-- race), or nil when the item doesn't say.
local function foreign_made(it, ctx)
    local ok, r = pcall(function() return it.maker_race end)
    if not ok or type(r) ~= 'number' or r < 0 or ctx.race == nil then return nil end
    return r ~= ctx.race
end

-- (0.105.30 live fixes) The one test of what mark_melt marks, shared with
-- the census' `meltable` count (ai-census, items().forbidden.meltable): the
-- brain proposed mark_melt from the raw forbidden-metal count ("18 metal
-- items lie forbidden") and the bridge refused it every time ("no worn or
-- enemy metal gear may be marked", 49 refusals on 8 Nov in all six forts).
-- Returns nil when the item is no melt clutter at all (passed over), false
-- and a skip word when it is but something keeps it (a tool, danger, a
-- masterwork, a squad's...), or true and its forbidden reason. An item
-- already marked is the caller's to count.
function melt_check(it, kind, ctx, keep_enemy, assigned)
    local f = it.flags
    if not U.on_ground(it) then return nil end
    if not is_metal(it) then return nil end
    local x, y, z = position(it)
    if not x then return nil end
    local reason = reason_of(it, kind, x, y, z, ctx)
    local w = wear(it)
    local enemy
    if f.forbid then
        enemy = reason == 'other_dead'
        if w < 1 and not enemy then return nil end
        if enemy and keep_enemy and w < 1 then return false, 'enemy_gear' end
    else
        if in_stockpile(ctx, x, y, z) then return nil end
        enemy = foreign_made(it, ctx) == true
        if w < 2 and not enemy then return nil end
        if enemy and keep_enemy and w < 2 then return false, 'enemy_gear' end
    end
    if is_tool(it, kind) then return false, 'tool' end
    local why = blocked(it, x, y, z, reason, ctx)
    if why then return false, why end
    if quality(it) >= 5 then return false, 'masterwork' end
    if (assigned or {})[it.id] then return false, 'assigned' end
    return true, reason
end

-- (0.105.30 live fixes) How many items mark_melt would mark now (melt_check,
-- uncapped): {n (the enemy's gear melted too), keep_enemy (kept, as the
-- Rules switch keep_enemy_gear says), already (marked before), siege}. The
-- player's own forbidden things ('unknown') count only with player_items.
function meltable(opts)
    opts = opts or {}
    local ctx = context(opts)
    local assigned = assigned_ids()
    local out = {n = 0, keep_enemy = 0, already = 0, siege = ctx.siege.on or nil}
    walk(GEAR, function(it, kind)
        if it.flags.melt then out.already = out.already + 1; return end
        if melt_check(it, kind, ctx, false, assigned) then
            out.n = out.n + 1
            if melt_check(it, kind, ctx, true, assigned) then out.keep_enemy = out.keep_enemy + 1 end
        end
    end)
    return out
end

-- Metal weapons, armour and ammo marked for melting (melt on, forbid and
-- dump off: a forbidden item isn't melted): the clutter, not the stock.
-- Only an item lying loose on the ground (never one in a bin, a hand or a
-- building), and of those:
--   forbidden: worn (wear >= 1) or a dead enemy's (other_dead; kept when
--     keep_enemy_gear and unworn);
--   not forbidden: only outside every stockpile, and worn (wear >= 2) or
--     made by another race (the enemy's left on the field; whether a maker
--     was an enemy or a trader can't be told, so never stock in a pile).
-- Never a pick or an axe (the miners' and woodcutters' tools), a masterwork,
-- an artifact, or a squad's assigned gear. opts: max (default 20),
-- keep_masterwork (only true: masterworks are never melted),
-- keep_enemy_gear, player_items. Returns also smelters, magma_smelters,
-- can_melt, already (marked before), melt_order (a waiting order's id) and
-- needs_order.
function mark_melt(opts, dry_run)
    opts = opts or {}
    if opts.keep_masterwork == false then
        return {ok = false, rejected = true, error = 'masterworks are never melted (keep_masterwork must stay true)'}
    end
    local ctx = context(opts)
    if ctx.siege.on then return siege_refusal(ctx, 'melting') end
    local max = clamp_max(opts.max, 20)
    local keep_enemy = opts.keep_enemy_gear == true
    local assigned = assigned_ids()
    local res = new_result(dry_run)
    res.already = 0
    local listed = {}
    pcall(function() for _, it in ipairs(df.global.world.items.other.ANY_MELT_DESIGNATED) do listed[it.id] = true end end)
    walk(GEAR, function(it, kind)
        if it.flags.melt then
            res.already = res.already + 1
            -- (0.105.48, A2-4) a mark from before this version set the flag
            -- alone: put it on the game's melt list too (cancel, then mark
            -- again: both keep the list sorted and without doubles)
            if not dry_run and not listed[it.id] and not it.flags.in_job then    -- (0.111) only one missing from the list
                pcall(function()
                    dfhack.items.cancelMelting(it)
                    if dfhack.items.markForMelting(it) then res.relisted = (res.relisted or 0) + 1 end
                end)
            end
            return
        end
        local ok, reason = melt_check(it, kind, ctx, keep_enemy, assigned)
        if ok == nil then return end
        if not ok then skip(res, reason); return end
        if not dry_run then
            -- (0.105.48, A2-4) DFHack's markForMelting: the flag and the
            -- game's melt list (world.items.other.ANY_MELT_DESIGNATED), where
            -- the smelter's melt job looks; the flag alone melts nothing
            local okm, marked = pcall(dfhack.items.markForMelting, it)
            if not (okm and marked) then skip(res, 'cannot_melt'); return end
            it.flags.forbid = false
            it.flags.dump = false
        end
        count(res, reason, kind)
        if res.n >= max then res.more = true; return false end
    end)
    res.marked = res.n
    res.smelters, res.magma_smelters = smelters()
    res.can_melt = res.smelters + res.magma_smelters > 0
    res.melt_order = melt_order()
    -- (0.105.48, A2-4) said only: the planner places the melt order (its
    -- order check and stuck hold), not this action
    res.needs_order = res.can_melt and res.melt_order == nil and (res.n + res.already) > 0
    if res.n == 0 and not dry_run and (res.relisted or 0) == 0 then
        res.ok, res.rejected, res.error = false, true, 'no worn or enemy metal gear may be marked for melting now'
    end
    return res
end

-- (0.105.51) The bodies DF never buries, marked for a garbage dump under
-- the sky (dump on, forbid off): a body or part lying loose on the ground
-- whose side (ai-util corpse_side) is another's and that was a person: of
-- the fort's race (a visitor's, a merchant's, another civ's dwarf) or with
-- a historical figure (an elf, a human, a goblin). An animal's carcass is
-- the butcher's and the refuse haulers'. None in a dump zone already, none
-- of the fort's own (fort_remains), none the masks keep (blocked). Without
-- a dump zone under the sky none is marked (skipped 'no_outside_dump'): an
-- indoor dump would only move the rot. E (R3): 10 dwarf visitors' bodies
-- lay unburied indoors for years, 668 indoor tiles of miasma.
function dump_bodies(ctx, want, max, res, dry_run)
    local outside = false
    for _, zn in ipairs(ctx.dumps) do if not zn.inside then outside = true end end
    res.bodies = 0
    walk({'CORPSE', 'CORPSEPIECE'}, function(it, kind)
        local f = it.flags
        if f.dump or f.removed or f.garbage_collect then return end
        if not U.on_ground(it) then return end
        -- (0.105.99) the one test the dead report counts by too (ai-util
        -- dumpable_other_body): a visitor's dwarf body carries DF's dead_dwarf
        -- flag, so fort_remains kept it and the report still counted it loose
        -- (B, 24 Nov: burial_others refused 44 times in 2 hours, one other
        -- civ's marksdwarf visitor lying on the surface)
        if not U.dumpable_other_body(it, kind, ctx) then return end
        local x, y, z = position(it)
        if x and in_dump(ctx.dumps, x, y, z) then return end
        -- (item8) dumped already, beside a dump on a ramp's edge (left_beside)
        if x and left_beside(ctx.dumps, x, y, z, ctx.edges) then skip(res, 'beside_dump'); return end
        if not outside then skip(res, 'no_outside_dump'); return end
        local reason = x and reason_of(it, kind, x, y, z, ctx) or 'unknown'
        -- (item4) forbidden_reason reads DF's dead_dwarf flag (or a dead
        -- owner) as 'own_dead' before the body's side: a forbidden visitor's
        -- body was skipped for 'reason' while the dead report counted it
        -- dumpable (B, 24 Nov: burial_others refused 16 times after 0.105.99).
        -- dumpable_other_body said another's above: it is other_dead here.
        if reason == 'own_dead' then reason = 'other_dead' end
        local why = blocked(it, x, y, z, reason, ctx)
        if why then skip(res, why); return end
        if reason ~= 'free' and not want[reason] then skip(res, 'reason'); return end
        if not dry_run then
            it.flags.dump = true
            it.flags.forbid = false
        end
        count(res, reason, kind)
        res.bodies = res.bodies + 1
        if res.n >= max then return false end
    end)
end

local function for_moods(it, kind, ctx)      -- a bone, shell or hair the moods are short of (ai-bodies)
    local ok, keep = pcall(function() return reqscript('ai-bodies').keep_part(it, kind, ctx) end)
    if not ok then return kind == 'CORPSEPIECE' end      -- (0.118n) can't be told: kept, for what the dump removes is gone for good
    return keep == true
end

-- (0.118y) Never metal arms, armour or bolts: the junk marking takes none to the dump, so what lies there fell in a fight.
local function near_metal(it) return ENEMY_JUNK[U.item_kind(it) or ''] and is_metal(it) end

-- (0.110 4.8) May this one, lying beside a dump and not marked, be marked again: true and its kind, or
-- false and why not. The one test for dump_near and for the report's near_refuse (they counted apart:
-- 14-63 items reported, not one of them taken).
local function near_takes(it, ctx)
    local kind = U.item_kind(it)
    if not NEAR_KINDS[kind or ''] then return false, 'kind' end
    if near_metal(it) then return false, 'metal' end
    if U.fort_remains(it, kind, ctx) then return false, 'own_remains' end
    -- (0.118) what DF dumped lies there forbidden: anything else only if it is refuse in itself. C, 252: armour, helms, meat,
    -- cheese and plants beside the dump, 41 pieces in two goes, marked by their kind alone
    if not (it.flags.forbid or it.flags.rotten or BODY_KINDS[kind] or IS_CLOTHES[kind] and wear(it) >= 2 and not is_metal(it)) then
        return false, 'sound'
    end
    if for_moods(it, kind, ctx) then return false, 'for_moods' end       -- (ai-bodies takes it off the dump list again)
    local why = blocked(it, it.pos.x, it.pos.y, it.pos.z, 'dumped', ctx)
    if why then return false, why end
    return true, kind
end

-- (item8) What lies beside a dump zone (near_items) of the refuse kinds
-- (NEAR_KINDS) marked for the dump again (dump on, forbid and melt off): DF
-- left it there forbidden and unmarked when the zone's tiles were full. Only
-- beside a flat zone (ramp_edge 0): beside a ramp's edge DF ends the job a
-- level off and leaves it there again (res.ramp_edge lists those zones).
-- Never the fort's own remains (the burial's), nor what the masks keep.
function dump_near(ctx, max, res, dry_run)
    res.near = 0
    for _, zn in ipairs(ctx.dumps) do
        local ok, edge = pcall(ramp_edge, zn)
        if not ok or edge > 0 then
            res.ramp_edge = res.ramp_edge or {}
            table.insert(res.ramp_edge, zn.id)
        else
            local go = near_items(zn, function(it)
                local f = it.flags
                if f.dump then return end
                local may, kind = near_takes(it, ctx)
                if not may then skip(res, kind); return end
                if not dry_run then
                    if f.melt then pcall(dfhack.items.cancelMelting, it) end
                    f.dump = true
                    f.forbid = false
                    f.melt = false
                end
                count(res, 'near', kind)
                res.near = res.near + 1
                if res.n >= max then res.more = true; return false end
            end)
            if go == false then break end
        end
    end
end

-- Junk marked for the garbage dump (dump on, forbid and melt off), lying
-- loose on the ground only: worn (wear >= 2) non-metal clothes and rags,
-- rotten food, and a dead other's non-metal gear. opts: reasons (the forbidden reasons taken,
-- and 'free' for what isn't forbidden; default own_dead, used_ammo,
-- other_dead; what isn't forbidden is taken whatever they say), max (default
-- 50), player_items ('unknown' is taken only when both it is listed and
-- player_items is true), bodies (0.105.51: true, the bodies DF never buries
-- too, dump_bodies), junk (false: those bodies alone), near (item8: true,
-- what lies beside a flat dump zone marked again, dump_near, and nothing
-- else). Refused (but in a dry run) when the fort has no dump zone.
function mark_dump(opts, dry_run)
    opts = opts or {}
    local ctx = context(opts)
    if ctx.siege.on then return siege_refusal(ctx, 'dumping') end
    if #ctx.dumps == 0 and not dry_run then
        return {ok = false, rejected = true, no_dump_zone = true, stale = {'disposal'},
                error = 'the fort has no garbage dump zone (place_dump first)'}
    end
    local want = set_of(opts.reasons, {'own_dead', 'used_ammo', 'other_dead', 'free'})
    local max = clamp_max(opts.max, 50)
    local res = new_result(dry_run)
    res.no_dump_zone = #ctx.dumps == 0 or nil
    local kinds = {}
    for _, k in ipairs(JUNK) do table.insert(kinds, k) end
    for _, k in ipairs(ROTS) do table.insert(kinds, k) end
    local rots = {}
    for _, k in ipairs(ROTS) do rots[k] = true end
    -- (item8) opts.near: what lies beside the dumps, alone
    if opts.near == true then
        dump_near(ctx, max, res, dry_run)
        res.marked = res.n
        if res.n == 0 and not dry_run then
            res.ok, res.rejected = false, true
            res.error = res.ramp_edge and ('DF leaves what it dumps beside zone %d again (a ramp at its edge): '
                .. 'nothing marked'):format(res.ramp_edge[1]) or 'nothing beside the dump may be marked again now'
        end
        return res
    end
    -- (0.105.51) opts.bodies: the bodies DF never buries first (dump_bodies)
    if opts.bodies == true then dump_bodies(ctx, want, max, res, dry_run) end
    if res.n >= max or opts.junk == false then      -- junk false: the bodies alone
        res.more = res.n >= max or nil
        res.marked = res.n
        if res.n == 0 and not dry_run then
            res.ok, res.rejected, res.error = false, true, 'no body DF leaves unburied may be marked for the dump now'
        end
        return res
    end
    walk(kinds, function(it, kind)
        local f = it.flags
        if f.dump then return end
        if not U.on_ground(it) then return end      -- never one in a bin, a hand or a building
        local x, y, z = position(it)
        local junk
        if rots[kind] then
            junk = f.rotten
        else
            local metal = is_metal(it)
            if not metal and IS_CLOTHES[kind] and wear(it) >= 2 then junk = true end
            if not junk and not metal and ENEMY_JUNK[kind] and f.forbid then junk = 'enemy' end
        end
        if not junk then return end
        -- (item8) dumped already, beside a dump on a ramp's edge: DF leaves it there again
        if x and left_beside(ctx.dumps, x, y, z, ctx.edges) then skip(res, 'beside_dump'); return end
        local reason = x and reason_of(it, kind, x, y, z, ctx) or 'unknown'
        if junk == 'enemy' and reason ~= 'other_dead' then return end
        if reason == 'dumped' then return end          -- in the dump already
        -- what isn't forbidden is junk whatever the reasons (the reasons pick the forbidden)
        local why = blocked(it, x, y, z, reason, ctx)
        if why then skip(res, why); return end
        if reason ~= 'free' and not want[reason] then skip(res, 'reason'); return end
        if not dry_run then
            -- (0.105.48, A2-4) off the game's melt list too
            if it.flags.melt then pcall(dfhack.items.cancelMelting, it) end
            it.flags.dump = true
            it.flags.forbid = false
            it.flags.melt = false
        end
        count(res, reason, kind)
        if res.n >= max then res.more = true; return false end
    end)
    res.marked = res.n
    if res.n == 0 and not dry_run then
        res.ok, res.rejected, res.error = false, true, 'no junk may be marked for the dump now'
    end
    return res
end

-- What dumping left in the dump zones removed from the game
-- (dfhack.items.remove, each in a pcall): only a FORBIDDEN loose item on the
-- ground there (what the haulers dump lands forbidden; an unforbidden one
-- lying there is somebody's, left alone). Never the remains of one of the
-- fort's own (a body or part of its race or its civ, or the dead_dwarf
-- flag: a ghost waits on those), one in a container or a unit's hands, one
-- that holds other items, an artifact, one a job holds, a building's part,
-- an owned one, or one the masks keep. opts: max (default 100), near
-- (item8: true, what DF dumped beside a zone too: forbidden, unmarked, of
-- the refuse kinds NEAR_KINDS, near_items; by_reason.near counts those).
-- (0.118) one test for the action and for the report's dumped_removable
local function removable(it, ctx)
    local f = it.flags
    if not f.forbid then return false, 'not_forbidden' end
    if not U.on_ground(it) then return false, 'held' end
    if f.container then return false, 'container' end
    local okc, inside = pcall(dfhack.items.getContainedItems, it)
    if okc and type(inside) == 'table' and #inside > 0 then return false, 'container' end
    if U.fort_remains(it, U.item_kind(it), ctx) then return false, 'own_remains' end
    -- (0.118) a mood still gets it out of the dump (ai-moods free_items); removed, it is gone
    if for_moods(it, U.item_kind(it), ctx) then return false, 'for_moods' end
    local why = blocked(it, it.pos.x, it.pos.y, it.pos.z, 'dumped', ctx)
    if why then return false, why end
    return true
end

function empty_dump(opts, dry_run)
    opts = opts or {}
    if opts.field == true then return reqscript('ai-field-clothes').clear(clamp_max(opts.max, 100), dry_run) end   -- (0.118q)
    local ctx = context(opts)
    if ctx.siege.on then return siege_refusal(ctx, 'emptying of the dump') end
    if #ctx.dumps == 0 then
        return {ok = false, rejected = true, no_dump_zone = true, stale = {'disposal'},
                error = 'the fort has no garbage dump zone'}
    end
    local max = clamp_max(opts.max, 100)
    local res = new_result(dry_run)
    res.failed = 0
    local function take(it, why0)
        local may, why = removable(it, ctx)
        if not may then skip(res, why); return end
        if not dry_run then
            local ok, r = pcall(dfhack.items.remove, it)
            if not ok or r == false then res.failed = res.failed + 1; return end
        end
        count(res, why0 or 'dumped', 'any')
        if res.n >= max then res.more = true; return false end
    end
    for _, zn in ipairs(ctx.dumps) do
        if zone_items(zn, take) == false then break end
    end
    if opts.near == true and res.n < max then
        for _, zn in ipairs(ctx.dumps) do
            -- (0.118w) a ramp's edge alone, as the report counts it: beside a flat dump what lies forbidden may be the player's
            local oke, edge = pcall(ramp_edge, zn)
            local go = not (oke and edge > 0) or near_items(zn, function(it)
                if it.flags.dump then return end
                if not NEAR_KINDS[U.item_kind(it) or ''] then skip(res, 'kind'); return end
                if near_metal(it) then skip(res, 'metal'); return end
                return take(it, 'near')
            end)
            if go == false then break end
        end
    end
    res.by_type = nil
    res.removed = res.n
    if res.n == 0 and not dry_run then
        res.ok, res.rejected = false, true
        res.error = res.failed > 0 and ('the game removed none of the %d items tried'):format(res.failed)
            or 'nothing in the dump may be removed now'
    end
    return res
end

-- DF's standing orders on refuse, dumping and forbidding, set by name
-- ('gather_refuse' or 'standing_orders_gather_refuse'): {name = 0|1 (or
-- true/false)}. Only the forbid_*, gather_* and dump_* orders that exist and
-- read 0 or 1 now; any other name refuses the whole call.
ORDER_FAMILIES = {'forbid_', 'gather_', 'dump_'}

local function order_global(name)
    if type(name) ~= 'string' then return nil end
    local short = name:gsub('^standing_orders_', '')
    local fam = false
    for _, p in ipairs(ORDER_FAMILIES) do
        if short:sub(1, #p) == p then fam = true end
    end
    if not fam or not short:match('^[%w_]+$') then return nil end
    return 'standing_orders_' .. short, short
end

function read_order(full)
    local ok, v = pcall(function() return df.global[full] end)
    if not ok then return nil end
    if v == true then return 1 elseif v == false then return 0 end
    return v
end

function set_standing_orders(orders, dry_run)
    if type(orders) ~= 'table' or next(orders) == nil then
        return {ok = false, rejected = true, error = 'set_standing_orders needs orders {name = 0|1}'}
    end
    local plan, was = {}, {}
    for name, v in pairs(orders) do
        local full, short = order_global(name)
        if not full then
            return {ok = false, rejected = true, error = 'set_standing_orders: not a refuse, dump or forbid order: ' .. tostring(name)}
        end
        if v == true then v = 1 elseif v == false then v = 0 end
        if v ~= 0 and v ~= 1 then
            return {ok = false, rejected = true, error = ('set_standing_orders: %s must be 0 or 1'):format(short)}
        end
        local cur = read_order(full)
        if cur == nil then
            return {ok = false, rejected = true, error = 'set_standing_orders: the game has no order ' .. short}
        end
        if cur ~= 0 and cur ~= 1 then
            return {ok = false, rejected = true, error = ('standing order %s reads %s, not 0 or 1: left alone'):format(short, tostring(cur))}
        end
        was[short] = cur
        if cur ~= v then plan[short] = {full = full, v = v} end
    end
    local set = {}
    for short, p in pairs(plan) do set[short] = p.v end
    if dry_run then return {ok = true, dry_run = true, would_set = next(set) and set or nil, now = was} end
    for _, p in pairs(plan) do
        local ok = pcall(function()
            -- the global's own kind: a bool order stays a bool
            local cur = df.global[p.full]
            if type(cur) == 'boolean' then df.global[p.full] = p.v == 1 else df.global[p.full] = p.v end
        end)
        if not ok or read_order(p.full) ~= p.v then
            return {ok = false, error = 'the game did not keep ' .. p.full, was = was}
        end
    end
    return {ok = true, set = next(set) and set or nil, was = was, unchanged = next(set) == nil or nil}
end

-- ---------------------------------------------------------------------------
-- The report section
-- ---------------------------------------------------------------------------

-- {dump_zones = [{id, x, y, z, inside, items, near_items, near_unmarked,
-- near_refuse (what mark_dump near takes), near_dumped, ramp_edge}], dumped_items, marked_dump,
-- marked_melt, smelters, magma_smelters, sealed_caverns, siege, invaders}
function report()
    local out, ctx = {dump_zones = {}, dumped_items = 0, marked_dump = 0, marked_melt = 0}, nil
    for _, zn in ipairs(dump_zones()) do
        local n = 0
        zone_items(zn, function(it)
            n = n + 1
            if out.dumped_removable ~= false then      -- (false: it can't be said, the count of all stands)
                local okt, may = pcall(function() ctx = ctx or context({}); return (removable(it, ctx)) end)
                if not okt then out.dumped_removable = false
                elseif may then out.dumped_removable = (out.dumped_removable or 0) + 1 end
            end
        end)
        if out.dumped_removable == nil then out.dumped_removable = 0 end
        -- (item8) and beside it: what DF left next to the zone (near_items),
        -- those no longer marked, those of them forbidden (DF's dumped mark)
        -- and of the refuse kinds (what empty_dump near takes), and the
        -- ring's ramps (ramp_edge: DF ends the dump job a level off)
        local near, unmarked, dumped, refuse = 0, 0, 0, 0
        pcall(near_items, zn, function(it)
            near = near + 1
            if not it.flags.dump then
                unmarked = unmarked + 1
                if it.flags.forbid and NEAR_KINDS[U.item_kind(it) or ''] and not near_metal(it) then
                    local okt, may = pcall(function() ctx = ctx or context({}); return (removable(it, ctx)) end)
                    if not okt or may then dumped = dumped + 1 end
                end
                if refuse then
                    local okt, may = pcall(function() ctx = ctx or context({}); return (near_takes(it, ctx)) end)
                    if not okt then refuse = nil elseif may then refuse = refuse + 1 end
                end
            end
        end)
        local okr, edge = pcall(ramp_edge, zn)
        table.insert(out.dump_zones, {id = zn.id, x = zn.x, y = zn.y, z = zn.z, inside = zn.inside, items = n,
                                      near_items = near, near_unmarked = unmarked, near_dumped = dumped,
                                      near_refuse = refuse,
                                      ramp_edge = okr and edge or nil})
        out.dumped_items = out.dumped_items + n
    end
    -- the marks: one pass over the items in play
    local list = items_of('IN_PLAY')
    if not list then
        local ok, all = pcall(function() return df.global.world.items.all end)
        list = ok and all or {}
    end
    -- (0.105.99) of the marked, those lying (or in a bin) on a tile under the
    -- sky outside every dump zone, not forbidden: DF's haulers leave them
    -- while its standing order "gather refuse from outside" is off (the
    -- wiki's Dump and Refuse pages). B (24 Nov): 135 marked, 89 of them
    -- outside, the order off, not one DumpItem job with 77 refuse haulers
    out.marked_dump_outside = 0
    local dumps, spots
    for _, it in ipairs(list) do
        local f = it.flags
        local dump, melt = f.dump, f.melt        -- (0.117 speed) the marks first: hardly an item of 20,000 has one
        if (dump or melt) and not (f.removed or f.garbage_collect) then
            if dump then
                out.marked_dump = out.marked_dump + 1
                if not f.forbid then
                    pcall(function()
                        local x, y, z = position(it)
                        if x and outside_tile(x, y, z) then
                            dumps = dumps or dump_zones()
                            if not in_dump(dumps, x, y, z) then
                                out.marked_dump_outside = out.marked_dump_outside + 1
                                -- (0.111) a danger beside it: nobody is sent there, wherever the dump is
                                spots = spots or U.danger_spots()
                                if U.near_danger(spots, x, y, z) then
                                    out.marked_dump_danger = (out.marked_dump_danger or 0) + 1
                                end
                            end
                        end
                    end)
                end
            end
            if melt then out.marked_melt = out.marked_melt + 1 end
        end
    end
    out.smelters, out.magma_smelters = smelters()
    out.melt_order = melt_order()
    out.sealed_caverns = sealed_caverns()
    local s = siege_state()
    out.siege, out.invaders = s.on, s.invaders
    return out
end
