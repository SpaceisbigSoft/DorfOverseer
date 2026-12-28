-- ai-bridge-actions-stores: the action handlers for the food store, pile links, provisions and artifacts on show, for disposal and world cleanup.
--
-- (0.113) A part of ai-bridge, not a script of its own: ai-bridge.lua loads it into its own environment, so
-- every name here is reqscript('ai-bridge').name and the names defined there are in reach. Split off ai-bridge-actions-civic.

if not BRIDGE_VERSION then qerror('ai-bridge-actions-stores is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-actions-stores'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local string_list = ACTIONS_PART_LOCALS.string_list   -- the locals of ai-bridge-actions-civic

---------------------------------------------------------------------------
-- (0.105.27) Disposal (lua/ai-disposal.lua): the forbidden things lying
-- about let go, melted, dumped, or (the dump's) removed; DF's standing
-- orders on refuse; a dump zone placed. Every item action leaves alone what
-- lies near danger, everything during a siege, the sealed caverns, the
-- cistern's tiles, artifacts, a living dwarf's things and (without
-- player_items) what no game reason explains.
---------------------------------------------------------------------------

-- (0.105.27 fixes) 'dumped' is no reason to unforbid: what the dump holds
-- would be stored, marked and dumped again for ever
local DISPOSAL_REASONS = {own_dead = true, used_ammo = true, other_dead = true, unknown = true}
-- a call's max at most: the same 500 as ai-disposal's MAX_CAP and the brain's
-- planner_config DISPOSAL_ACTION_MAX (a test checks the three agree)
local DISPOSAL_MAX = 500
local DUMP_REASONS = {own_dead = true, used_ammo = true, other_dead = true, free = true, unknown = true}

-- opts for the item actions: reasons (a list from `allowed`), max (1..DISPOSAL_MAX),
-- player_items (bool); or nil, error
local function disposal_opts(a, allowed, name)
    local o = {}
    if a.reasons ~= nil then
        o.reasons = string_list(a.reasons, allowed, 10)
        if not o.reasons then
            return nil, ('%s: reasons is a list of %s'):format(name, table.concat(sorted_keys(allowed), ', '))
        end
    end
    if a.max ~= nil then
        o.max = int_in(a.max, 1, DISPOSAL_MAX)
        if not o.max then return nil, ('%s: max is 1-%d'):format(name, DISPOSAL_MAX) end
    end
    for _, k in ipairs({'player_items', 'keep_masterwork', 'keep_enemy_gear', 'field', 'bodies', 'junk', 'near'}) do   -- (0.105.51) bodies, junk: mark_dump's; (item8) near: mark_dump's and empty_dump's
        if a[k] ~= nil and type(a[k]) ~= 'boolean' then return nil, ('%s: %s is true or false'):format(name, k) end
        o[k] = a[k]
    end
    return o
end

function act_unforbid_items(a)
    local o, err = disposal_opts(a, DISPOSAL_REASONS, 'unforbid_items')
    if not o then return reject(err) end
    return reqscript('ai-disposal').unforbid_items(o, a.dry_run == true)
end

-- The marks set (on the game's melt list). (0.105.48, A2-4) The smelter's
-- "melt a metal object" order is the planner's (disposal_melt_order, through
-- its order check and stuck hold): DF 50 makes no melt job by itself (DF
-- wiki, Melt: "the job order will still need to be made at a smelter"), and
-- an order placed here went past both.
function act_mark_melt(a)
    local o, err = disposal_opts(a, {}, 'mark_melt')
    if not o then return reject(err) end
    return reqscript('ai-disposal').mark_melt(o, a.dry_run == true)
end

function act_mark_dump(a)
    local o, err = disposal_opts(a, DUMP_REASONS, 'mark_dump')
    if not o then return reject(err) end
    return reqscript('ai-disposal').mark_dump(o, a.dry_run == true)
end

function act_empty_dump(a)
    local o, err = disposal_opts(a, {}, 'empty_dump')
    if not o then return reject(err) end
    return reqscript('ai-disposal').empty_dump(o, a.dry_run == true)
end

function act_set_standing_orders(a)
    if type(a.orders) ~= 'table' then return reject('set_standing_orders needs orders {name = 0|1}') end
    return reqscript('ai-disposal').set_standing_orders(a.orders, a.dry_run == true)
end

-- A garbage dump zone: on the surface, or (inside = true) in a dug room near
-- the entrance. The builder places it (ai-builder-dump place_dump_zone, (r9)
-- group settings'); refused while the fort has one of that kind already.
-- place_dump_zone(inside, dry_run) is expected to return a table as
-- place_surface does: {ok = true, kind = 'dump', x, y, z or elevation,
-- inside, dry_run} or {ok = false, rejected?, waiting?, error}.
-- (item8) move = true (outside only): the outside dump whose edge is a
-- ramp's (ai-disposal ramp_edge > 0; DF leaves what it dumps on the ramp)
-- replaced by a flat one, the old zone removed once the new one stands.
function act_place_dump(a)
    if a.inside ~= nil and type(a.inside) ~= 'boolean' then return reject('place_dump: inside is true or false') end
    if a.move ~= nil and type(a.move) ~= 'boolean' then return reject('place_dump: move is true or false') end
    local inside = a.inside == true
    if a.move and inside then return reject('place_dump: move is for the dump outside') end
    local okz, zones = pcall(function() return reqscript('ai-disposal').dump_zones() end)
    local move_from
    if okz then
        for _, zn in ipairs(zones) do
            local oke, edge = pcall(function() return reqscript('ai-disposal').ramp_edge(zn) end)
            if a.move and not move_from and zn.inside == false and oke and edge > 0 then
                move_from = zn.id
            elseif zn.inside == inside then
                return {ok = false, rejected = true, nothing_to_do = true, stale = {'disposal'}, zone_id = zn.id,
                        error = ('the fort has a garbage dump %s already (zone %d at x%d y%d)')
                            :format(inside and 'inside' or 'outside', zn.id, zn.x, zn.y)}
            end
        end
    end
    local okb, B = pcall(reqscript, 'ai-builder')
    if not okb or type(B) ~= 'table' or type(B.place_dump_zone) ~= 'function' then
        return {ok = false, error = 'the builder has no place_dump_zone (ai-builder-dump.lua is older than this bridge)'}
    end
    if a.move and not move_from then
        return {ok = false, rejected = true, nothing_to_do = true, stale = {'disposal'},
                error = 'place_dump: no dump outside has a ramp at its edge (nothing to move)'}
    end
    local ok, r = pcall(B.place_dump_zone, inside, a.dry_run == true, move_from and {move_from = move_from} or nil)
    if not ok then return {ok = false, error = 'place_dump_zone failed: ' .. tostring(r):sub(1, 300)} end
    if type(r) ~= 'table' then return {ok = false, error = 'place_dump_zone returned ' .. type(r) .. ', not a table'} end
    if r.ok == nil then r.ok = false end
    r.inside = inside
    return r
end

---------------------------------------------------------------------------
-- (0.105.40, 13e) World cleanup (lua/ai-cleanup.lua): what no dwarf can
-- clean up, taken off the map only past the brain's thresholds. Each takes
-- dry_run (counts, changes nothing).
---------------------------------------------------------------------------

-- (0.105.40 review) the Rules' World cleanup: 'off', 'safe' or 'full' (nil:
-- the settings can't be read). Every cleanup action is refused at off (or
-- unread); cleanup_units, and cleanup_items at level full, need full.
local function cleanup_setting()
    local ok, s = pcall(function() return reqscript('ai-overseer-settings').load_settings() end)
    if ok and type(s) == 'table' and (s.world_cleanup == 'off' or s.world_cleanup == 'safe'
                                      or s.world_cleanup == 'full') then
        return s.world_cleanup
    end
    return nil
end

local function cleanup_off(name, setting)
    if setting == 'off' or setting == nil then
        return reject(name .. ': the Rules\' World cleanup is ' .. tostring(setting or 'unreadable'))
    end
    return nil
end

local function cleanup_num(a, key, lo, hi, name)
    if a[key] == nil then return true, nil end
    local n = int_in(a[key], lo, hi)
    if not n then return false, ('%s: %s is %d-%d'):format(name, key, lo, hi) end
    return true, n
end

-- unreachable items, unreachable for a year (min_age), oldest first: max a
-- call. level: 'safe' (the default: only the low-value kinds) or 'full' (any
-- kind; only while the Rules' World cleanup is at full: else read as safe)
function act_cleanup_items(a)
    local o = {}
    for _, k in ipairs({{'max', 1, 500}, {'min_age', 100800, 40320000}, {'min_count', 0, 10000000}}) do
        local ok, v = cleanup_num(a, k[1], k[2], k[3], 'cleanup_items')
        if not ok then return reject(v) end
        o[k[1]] = v
    end
    if a.level ~= nil and a.level ~= 'safe' and a.level ~= 'full' then
        return reject('cleanup_items: level is safe or full')
    end
    local setting = cleanup_setting()
    local off = cleanup_off('cleanup_items', setting)
    if off then return off end
    o.level = a.level or 'safe'
    if o.level == 'full' and setting ~= 'full' then o.level = 'safe' end
    return reqscript('ai-cleanup').cleanup_items(o, a.dry_run == true)
end

-- unreachable hostile or wild creatures that are no historical figure, a season unreachable
function act_cleanup_units(a)
    local o = {}
    for _, k in ipairs({{'max', 1, 100}, {'min_age', 100800, 40320000}}) do
        local ok, v = cleanup_num(a, k[1], k[2], k[3], 'cleanup_units')
        if not ok then return reject(v) end
        o[k[1]] = v
    end
    if a.kinds ~= nil then
        o.kinds = string_list(a.kinds, {hostile = true, wild = true}, 2)
        if not o.kinds then return reject('cleanup_units: kinds is a list of hostile, wild') end
    end
    local setting = cleanup_setting()
    if setting ~= 'full' then
        return reject('cleanup_units: only while the Rules\' World cleanup is full (it is '
                      .. tostring(setting or 'unreadable') .. ')')
    end
    return reqscript('ai-cleanup').cleanup_units(o, a.dry_run == true)
end

-- the spatter on the map's blocks (scope outside the fort's areas, or all), budget_ms a call
function act_cleanup_spatter(a)
    if a.scope ~= nil and a.scope ~= 'outside' and a.scope ~= 'all' then
        return reject('cleanup_spatter: scope is outside or all')
    end
    local ok, b = cleanup_num(a, 'budget_ms', 10, 500, 'cleanup_spatter')
    if not ok then return reject(b) end
    local off = cleanup_off('cleanup_spatter', cleanup_setting())
    if off then return off end
    return reqscript('ai-cleanup').cleanup_spatter({scope = a.scope, budget_ms = b}, a.dry_run == true)
end

-- long-dead units nobody refers to, off the game's active list (as fix/dead-units)
function act_cleanup_dead_units(a)
    local o = {}
    for _, k in ipairs({{'max', 1, 2000}, {'min_age', 100800, 40320000}}) do
        local ok, v = cleanup_num(a, k[1], k[2], k[3], 'cleanup_dead_units')
        if not ok then return reject(v) end
        o[k[1]] = v
    end
    local off = cleanup_off('cleanup_dead_units', cleanup_setting())
    if off then return off end
    return reqscript('ai-cleanup').cleanup_dead_units(o, a.dry_run == true)
end

-- (0.105.40 M5) hauling balanced (lua/ai-hauling.lua): idle civilians who
-- don't haul put on the AI's own hauling detail; key specialists taken off
-- hauling (back = true: given it back). Never the player's details.
function act_add_haulers(a)
    local n = int_in(a.count, 1, 10)
    if not n then return reject('add_haulers needs count 1-10') end
    return reqscript('ai-hauling').add_haulers(n, a.dry_run == true, txt)
end

function act_relieve_haulers(a)
    -- (0.105.119 item33) cooks: the best free cooks (ids) kept at the kitchen,
    -- off hauling and with the cooking labour; with back, every one given back
    if a.cooks ~= nil then
        local ids = {}
        for _, v in ipairs(type(a.cooks) == 'table' and a.cooks or {}) do
            local id = whole_number(v)
            if id then table.insert(ids, id) end
        end
        if #ids > 5 then return reject('relieve_haulers: at most 5 cooks') end
        if #ids == 0 and a.back ~= true then return reject('relieve_haulers: cooks needs unit ids (or back)') end
        return reqscript('ai-hauling').relieve_cooks(ids, a.back == true, a.dry_run == true, txt)
    end
    local n = int_in(a.count, 1, 5)
    if not n then return reject('relieve_haulers needs count 1-5') end
    -- (0.105.40b fix) shrink: the AI's own detail's extra haulers taken off it
    if a.back == true and a.shrink == true then return reject('relieve_haulers: back or shrink, not both') end
    return reqscript('ai-hauling').relieve_haulers(n, a.back == true, a.dry_run == true, txt, a.shrink == true,
                                                 a.light == true)   -- (0.109.4) back, but only the lightly relieved
end

-- (0.105.40b, M6) The food store (lua/ai-food-store.lua): a food pile near a
-- kitchen or still, about `tiles` tiles, taking `barrels` barrels (more: the
-- near ones are full); an AI food pile's max barrels (never the player's).
function act_food_pile(a)
    local id = whole_number(a.building_id)
    if not id then return reject('food_pile needs building_id (a kitchen or still)') end
    local o = {building_id = id, more = a.more == true}
    for _, k in ipairs({{'tiles', 4, 64}, {'barrels', 0, 100}, {'reach', 4, 30}}) do
        if a[k[1]] ~= nil then
            local n = int_in(a[k[1]], k[2], k[3])
            if not n then return reject(('food_pile: %s is %d-%d'):format(k[1], k[2], k[3])) end
            o[k[1]] = n
        end
    end
    return reqscript('ai-food-store').food_pile(o, a.dry_run == true)
end

function act_food_barrels(a)
    local id = whole_number(a.pile_id)
    if not id then return reject('food_barrels needs pile_id') end
    local n = int_in(a.barrels, 0, 100)
    if not n then return reject('food_barrels: barrels is 0-100') end
    return reqscript('ai-food-store').food_barrels({pile_id = id, barrels = n}, a.dry_run == true)
end

-- (0.105.41, item 2) Wheelbarrows and feeder links (lua/ai-pile-links.lua):
-- an AI stone pile's max wheelbarrows; an AI feeder pile linked to its
-- workshop (links_only: fed from the AI's bigger pile of its kind, taking
-- from links only), or unlinked. Never the player's piles or workshops.
function act_pile_barrows(a)
    local id = whole_number(a.pile_id)
    if not id then return reject('pile_barrows needs pile_id') end
    local n = int_in(a.barrows, 0, 10)
    if not n then return reject('pile_barrows: barrows is 0-10') end
    return reqscript('ai-pile-links').set_barrows({pile_id = id, barrows = n}, a.dry_run == true)
end

function act_feeder_link(a)
    local id = whole_number(a.pile_id)
    if not id then return reject('feeder_link needs pile_id (an AI feeder pile)') end
    if a.unlink == true and a.links_only == true then return reject('feeder_link: unlink or links_only, not both') end
    return reqscript('ai-pile-links').link_feeder({pile_id = id, unlink = a.unlink == true,
                                                   links_only = a.links_only == true}, a.dry_run == true)
end

-- (0.105.41, item 4) Provisions from the land (lua/ai-provisions.lua):
-- hunters (count more, or the AI's own off the hunt: stop), DF's standing
-- orders on butchering, tanning and cooking, a fruit-gathering zone over the
-- fruit trees near the fort, farm plots on a cavern's soil near `at`.
function act_hunters(a)
    if a.stop == true then return reqscript('ai-provisions').hunters({stop = true}, a.dry_run == true, txt) end
    local n = int_in(a.count, 1, 5)
    if not n then return reject('hunters needs count 1-5 (or stop = true)') end
    return reqscript('ai-provisions').hunters({count = n}, a.dry_run == true, txt)
end

function act_food_standing(a)
    if type(a.orders) ~= 'table' then return reject('food_standing needs orders {name = 0|1}') end
    return reqscript('ai-provisions').food_standing({orders = a.orders}, a.dry_run == true)
end

function act_fruit_zone(a)
    -- (item6) pause = true / false: the AI's fruit zones paused (food to spare) or set going again
    if a.pause ~= nil then
        if type(a.pause) ~= 'boolean' then return reject('fruit_zone: pause is true or false') end
        return reqscript('ai-provisions').fruit_pause(a.pause, a.dry_run == true)
    end
    local o = {}
    if a.min_trees ~= nil then
        o.min_trees = int_in(a.min_trees, 1, 50)
        if not o.min_trees then return reject('fruit_zone: min_trees is 1-50') end
    end
    return reqscript('ai-provisions').fruit_zone(o, a.dry_run == true)
end

function act_cavern_farm(a)
    local at = type(a.at) == 'table' and a.at or nil
    local x, y, z = at and whole_number(at.x), at and whole_number(at.y), at and whole_number(at.z)
    if not (x and y and z) then return reject('cavern_farm needs at {x, y, z} (a cavern tile)') end
    local n = int_in(a.tiles, 4, 60)
    if not n then return reject('cavern_farm needs tiles 4-60') end
    return reqscript('ai-provisions').cavern_farm({at = {x = x, y = y, z = z}, tiles = n}, a.dry_run == true)
end

-- (item 12) The fort's artifacts shown: display furniture built in the AI's
-- own rooms, an artifact of the AI's put on display (lua/ai-artifacts.lua)
function act_place_display(a)
    local id = whole_number(a.zone_id)
    if not id then return reject('place_display needs zone_id (a location\'s or hall\'s zone)') end
    if a.kind ~= nil and a.kind ~= 'pedestal' and a.kind ~= 'case' then
        return reject('place_display: kind is pedestal or case')
    end
    return reqscript('ai-artifacts').place_display({zone_id = id, kind = a.kind or 'pedestal'}, a.dry_run == true)
end
