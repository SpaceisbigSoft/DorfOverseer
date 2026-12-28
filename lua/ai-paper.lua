-- (item9) Paper, scrolls and codices for the library. The coverage audit's
-- "should" list: the library had 0 books and 5 of 10 sheets of paper, and
-- the kiln's parchment chain (brain/planner_industry.py _kiln_rules) needs
-- limestone and fresh hides; "paper from plants still open".
--
-- DF's writing materials (vanilla reaction_other.txt; the codes below are
-- the ones remembered, NOT read from the raws here, so every one is looked
-- up in the game's own reactions, and a reaction of the right shape is used
-- when the code differs):
--
--   slurry   a plant (one with a paper-slurry material product) milled into
--            slurry at a quern or millstone       (MAKE_SLURRY_FROM_PLANT?)
--   press    the slurry pressed into a sheet of paper at a screw press
--                                                  (PRESS_PLANT_PAPER?)
--   papyrus  papyrus sedge made straight into a sheet at the farmer's (MAKE_SHEET_FROM_PLANT)
--   scroll   a sheet and scroll rollers rolled into a blank scroll
--                                                  (MAKE_SCROLL?)
--   codex    a quire and a book binding bound into a codex  (BIND_BOOK?)
--
-- (sheets into blank quires, MAKE_QUIRE, are the kiln chain's, already
-- ordered by the planner.)
--
--   reaction(kind)   the game's reaction code for a kind, or nil (cached a
--                    world)
--   report()         the `paper` section: each kind's reaction (code, the
--                    workshops it is made at, how many of its main input are
--                    free), the quires, scrolls and codices (blank and
--                    written), the scroll rollers and book bindings free.
--   sheets_held(out) (item5) the free sheets stuck in a workshop (none
--                    of the piles takes sheets) and the piles that do
--   orders_open()    (fix6) a work order of a paper step still in the
--                    manager's list: the bridge keeps no cached copy of the
--                    section meanwhile, so the report after the order is done
--                    counts what it used (not a day-old copy that orders the
--                    step again)
--@ module = true

KINDS = {
    slurry = {codes = {'MAKE_SLURRY_FROM_PLANT', 'MAKE_PAPER_SLURRY'}, words = {'SLURRY', 'PULP'}, counts = true},
    press = {codes = {'PRESS_PLANT_PAPER', 'PRESS_PAPER'}, words = {'PAPER'}, counts = true},
    papyrus = {codes = {'MAKE_SHEET_FROM_PLANT', 'MAKE_PAPYRUS', 'PRESS_PAPYRUS'}, words = {'SHEET', 'PAPYRUS'}, counts = true},   -- (merge: vanilla 53.17's code checked in reaction_other.txt)
    scroll = {codes = {'MAKE_SCROLL'}, words = {'SCROLL'}},
    codex = {codes = {'BIND_BOOK', 'MAKE_CODEX', 'BIND_CODEX'}, words = {'BOOK', 'CODEX'}},
}
KIND_ORDER = {'slurry', 'press', 'papyrus', 'scroll', 'codex'}
CUSTOM_NAMES = {SCREW_PRESS = 'ScrewPress', SOAP_MAKER = 'SoapMaker', SOAP_MAKERS = 'SoapMaker'}
ITEMS_MAX = 40000       -- input items looked at a report at most (each list)

-- the reaction codes found, by the world's save folder and kind
CACHE = CACHE or {}
-- (r1g9) the world by its name (ai-util world_name), not the save folder
-- DF's seasonal autosave renames
local function world_key()
    local okw, world = pcall(function() return reqscript('ai-util').world_name() end)
    if not okw or type(world) ~= 'string' then
        okw, world = pcall(function() return df.global.world.cur_savegame.save_dir end)
    end
    return okw and world ~= nil and tostring(world) or ''
end
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-paper'] = function(sc)
        if sc == SC_WORLD_UNLOADED or sc == SC_MAP_UNLOADED then CACHE = {}; ASKED = {} end
    end
end

local function item_type_name(t)
    local ok, n = pcall(function() return df.item_type[t] end)
    return ok and n or nil
end

local function reagent_types(rx)
    local out = {}
    pcall(function()
        for _, rg in ipairs(rx.reagents) do
            local okt, t = pcall(function() return rg.item_type end)
            table.insert(out, okt and item_type_name(t) or '?')
        end
    end)
    return out
end

-- the product items' types, and the TOOL ones' subtype ids
local function product_types(rx)
    local out = {}
    pcall(function()
        for _, pr in ipairs(rx.products) do
            local okt, t = pcall(function() return pr.item_type end)
            local name = okt and item_type_name(t) or nil
            if name == 'TOOL' then
                local oks, id = pcall(function()
                    return dfhack.items.getSubtypeDef(df.item_type.TOOL, pr.item_subtype).id
                end)
                if oks and id then name = 'TOOL:' .. id end
            end
            if name then table.insert(out, name) end
        end
    end)
    return out
end

local function has(list, v)
    for _, x in ipairs(list) do if x == v then return true end end
    return false
end

local function text_of(rx)
    local okc, code = pcall(function() return rx.code end)
    local okn, name = pcall(function() return rx.name end)
    return ((okc and tostring(code) or '') .. ' ' .. (okn and tostring(name) or '')):upper()
end

local function says(rx, words)
    local text = text_of(rx)
    for _, w in ipairs(words) do if text:find(w, 1, true) then return true end end
    return false
end

-- a reagent's material product wanted (HAS_MATERIAL_REACTION_PRODUCT), '' if none
local function wanted_product(rg)
    local ok, v = pcall(function() return rg.has_material_reaction_product end)
    return ok and v ~= nil and tostring(v) or ''
end

-- (the reaction's shape, for a game whose code differs from the remembered one)
SHAPES = {
    slurry = function(rx, ins, outs)
        return has(ins, 'PLANT') and not has(outs, 'SHEET') and says(rx, KINDS.slurry.words)
    end,
    press = function(rx, ins, outs)
        return has(outs, 'SHEET') and not has(ins, 'PLANT') and not has(ins, 'CORPSEPIECE')
            and not says(rx, {'PARCHMENT', 'PAPYRUS'})
    end,
    papyrus = function(rx, ins, outs)
        return has(outs, 'SHEET') and has(ins, 'PLANT')
    end,
    scroll = function(rx, ins, outs)
        return has(outs, 'TOOL:ITEM_TOOL_SCROLL')
    end,
    codex = function(rx, ins, outs)
        return has(outs, 'BOOK')
    end,
}

local function reactions()
    local ok, list = pcall(function() return df.global.world.raws.reactions.reactions end)
    return ok and list or {}
end

-- The game's reaction for a paper kind: a remembered code the game has, else
-- the first reaction of that shape. The reaction itself, or nil.
function find_reaction(kind)
    local k = KINDS[kind]
    if not k then return nil end
    local all = reactions()
    for _, code in ipairs(k.codes) do
        for _, rx in ipairs(all) do
            local okc, c = pcall(function() return rx.code end)
            if okc and c == code then return rx end
        end
    end
    for _, rx in ipairs(all) do
        local okm, match = pcall(SHAPES[kind], rx, reagent_types(rx), product_types(rx))
        if okm and match then return rx end
    end
    return nil
end

-- its code, cached a world (false: none)
function reaction(kind)
    local key = world_key() .. '|' .. tostring(kind)
    if CACHE[key] == nil then
        local rx = find_reaction(kind)
        local ok, code = pcall(function() return rx and rx.code end)
        CACHE[key] = (ok and code) or false
    end
    return CACHE[key] or nil
end

-- (fix6) the tools a paper step's order makes (wooden_scroll_rollers, wooden_book_binding)
PAPER_TOOLS = {ITEM_TOOL_SCROLL_ROLLERS = true, ITEM_TOOL_BOOK_BINDING = true}

function orders_open()
    local codes = {MAKE_QUIRE = true}       -- (0.118v) it uses the sheets up too
    for _, kind in ipairs(KIND_ORDER) do
        local c = reaction(kind)
        if c then codes[c] = true end
    end
    local open = false
    pcall(function()
        for _, o in ipairs(df.global.world.manager_orders.all) do
            local rn = o.reaction_name
            if rn and rn ~= '' and codes[rn] then open = true; return end
            if o.item_subtype and o.item_subtype >= 0 then
                local okd, def = pcall(dfhack.items.getSubtypeDef, df.item_type.TOOL, o.item_subtype)
                if okd and def and PAPER_TOOLS[def.id] and df.job_type[o.job_type] == 'MakeTool' then
                    open = true; return
                end
            end
        end
    end)
    return open
end

-- the workshops a reaction is made at, by the brain's names (Quern,
-- Millstone, Farmers, Craftsdwarfs, ScrewPress, Custom:<code>)
function reaction_shops(rx)
    local out = {}
    pcall(function()
        local b = rx.building
        for i, t in ipairs(b.type) do
            local sub = b.subtype[i]
            local tn = df.building_type[t]
            local name
            if tn == 'Workshop' then
                name = df.workshop_type[sub]
                if name == 'Custom' then
                    local okd, code = pcall(function() return df.building_def.find(b.custom[i]).code end)
                    name = okd and code and (CUSTOM_NAMES[code] or ('Custom:' .. code)) or nil
                end
            elseif tn == 'Furnace' then
                name = df.furnace_type[sub]
            end
            if name and not has(out, name) then table.insert(out, name) end
        end
    end)
    return out
end

-- the reaction's main reagent: the one wanting a material product, else the first
local function main_reagent(rx)
    local first
    pcall(function()
        for _, rg in ipairs(rx.reagents) do
            first = first or rg
            if wanted_product(rg) ~= '' then first = rg; error('found') end
        end
    end)
    return first
end

local function free(it)
    local f = it.flags
    return not (f.forbid or f.garbage_collect or f.rotten or f.trader or f.removed or f.in_job or f.dump)
end

-- (R2 h3) a reagent's reaction class wanted (REACTION_CLASS), '' if none
local function wanted_class(rg)
    local ok, v = pcall(function() return rg.reaction_class end)
    return ok and v ~= nil and tostring(v) or ''
end

-- rclass (R2 h3): the reagent's reaction class, matched against the material's
-- own classes when it names one (a press reagent of REACTION_CLASS form counted
-- nothing before: the six forts' press inputs stayed 0)
local function material_has(it, want, words, seen, rclass)
    local okk, key = pcall(function() return tostring(it:getMaterial()) .. ':' .. tostring(it:getMaterialIndex()) end)
    key = okk and key or nil
    if key and seen[key] ~= nil then return seen[key] end
    local found = false
    if rclass and rclass ~= '' then
        pcall(function()
            local mi = dfhack.matinfo.decode(it)
            for _, c in ipairs(mi.material.reaction_class) do
                if tostring(c.value or c) == rclass then found = true end
            end
        end)
        if found then
            if key then seen[key] = true end
            return true
        end
    end
    pcall(function()
        local mi = dfhack.matinfo.decode(it)
        for _, p in ipairs(mi.material.reaction_product.id) do
            local v = tostring(p.value or p)
            if want ~= '' then
                if v == want then found = true end
            else
                for _, w in ipairs(words) do if v:find(w, 1, true) then found = true end end
            end
        end
    end)
    if key then seen[key] = found end
    return found
end

-- how many of a reaction's main input are free (stack sizes summed)
function count_inputs(rx, kind)
    local rg = main_reagent(rx)
    if not rg then return 0 end
    local okt, t = pcall(function() return rg.item_type end)
    local list_name = okt and item_type_name(t) or nil
    if not list_name or list_name == 'NONE' then return 0 end
    local want = wanted_product(rg)
    local rclass = want == '' and wanted_class(rg) or ''
    local words = KINDS[kind] and KINDS[kind].words or {}
    local n, looked, seen = 0, 0, {}
    pcall(function()
        for _, it in ipairs(df.global.world.items.other[list_name]) do
            looked = looked + 1
            if looked > ITEMS_MAX then break end
            if free(it) and material_has(it, want, words, seen, rclass) then
                local oks, sz = pcall(function() return it:getStackSize() end)
                n = n + (oks and sz or 1)
            end
        end
    end)
    return n
end

local function written(it)
    local w = false
    pcall(function()
        for _, imp in ipairs(it.improvements) do
            if imp:getType() == df.improvement_type.WRITING then w = true end
        end
    end)
    return w
end

function report()
    local out = {reactions = {}, quires_blank = 0, quires_written = 0, scrolls_blank = 0, scrolls_written = 0,
                 codices = 0, rollers = 0, bindings = 0, sheets = 0, thread = 0}
    for _, kind in ipairs(KIND_ORDER) do
        local rx = find_reaction(kind)
        local e = {code = false}
        if rx then
            pcall(function() e.code = rx.code end)
            e.shops = reaction_shops(rx)
            if KINDS[kind].counts then e.inputs = count_inputs(rx, kind) end
        end
        out.reactions[kind] = e
    end
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.TOOL) do
            if free(it) then
                local id = it.subtype and it.subtype.id
                if id == 'ITEM_TOOL_QUIRE' then
                    if written(it) then out.quires_written = out.quires_written + 1
                    else out.quires_blank = out.quires_blank + 1 end
                elseif id == 'ITEM_TOOL_SCROLL' then
                    if written(it) then out.scrolls_written = out.scrolls_written + 1
                    else out.scrolls_blank = out.scrolls_blank + 1 end
                elseif id == 'ITEM_TOOL_SCROLL_ROLLERS' then out.rollers = out.rollers + 1
                elseif id == 'ITEM_TOOL_BOOK_BINDING' then out.bindings = out.bindings + 1
                end
            end
        end
    end)
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.BOOK) do
            out.codices = out.codices + 1
        end
    end)
    -- (merge) BIND_BOOK takes a quire, a binding and thread (vanilla 53.17): free thread counted
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.THREAD) do
            if free(it) then out.thread = out.thread + 1 end
        end
    end)
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.SHEET) do
            if free(it) then
                local oks, sz = pcall(function() return it:getStackSize() end)
                out.sheets = out.sheets + (oks and sz or 1)
            end
        end
    end)
    pcall(function() sheets_held(out) end)
    pcall(function() out.writing = writing() end)
    pcall(function()
        -- (0.112) counted as library_first will find them: 8 of 8 asks refused in half a year (24 Dec), what waited lay out of reach
        local p, b = library_jobs()
        local rp, rb = in_reach(p), in_reach(b)
        out.to_carry = {paper = #rp, books = #rb, far = #p + #b - #rp - #rb}
    end)
    return out
end

-- (0.109.1) Books and paper on their way to the library. DF makes a job for each (StoreItemInLocation) and gives it out
-- last of all: the night of 24 Dec A, B and F had 45 to 78 such jobs for years, none taken; A's four books lay where
-- their visitors left them for five seasons, B's six on the library's own chairs, where the reader put them down. So a
-- few of them are done first (ai-feat-donow, class library): blank quires and scrolls (what the scholars write on),
-- then books. Only what a citizen can walk to; each call takes those asked for least often.
CARRY_MAX = 3
ASKED = ASKED or {}         -- job id -> times asked for, since the script was loaded

function library_jobs()
    local paper, books, link = {}, {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and df.job_type[j.job_type] == 'StoreItemInLocation' and not dfhack.job.getWorker(j) then
            pcall(function()
                local it = j.items[0].item
                if it:getType() == df.item_type.BOOK then return table.insert(books, j) end    -- (0.113) a book has no subtype to read
                local id = it.subtype and it.subtype.id
                if id == 'ITEM_TOOL_QUIRE' or id == 'ITEM_TOOL_SCROLL' then
                    table.insert(written(it) and books or paper, j)
                end
            end)
        end
        link = link.next
    end
    return paper, books
end

-- Of these jobs those whose thing lies where a citizen can walk.
function in_reach(jobs)
    local out = {}
    if #jobs == 0 then return out end
    local okg, groups = pcall(function() return reqscript('ai-builder').citizen_groups() end)
    for _, j in ipairs(jobs) do
        local ok, there = pcall(function()
            local x, y, z = dfhack.items.getPosition(j.items[0].item)
            return not okg or groups[dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))] ~= nil
        end)
        if ok and there then table.insert(out, j) end
    end
    return out
end

function library_first(a)
    local paper, books = library_jobs()
    local list = {}
    for k, jobs in ipairs({in_reach(paper), in_reach(books)}) do
        for _, j in ipairs(jobs) do table.insert(list, {j = j, k = k, n = ASKED[j.id] or 0}) end
    end
    if #list == 0 then return {ok = false, rejected = true, error = 'no paper or book within reach waits to be carried'} end
    table.sort(list, function(p, q)
        if p.n ~= q.n then return p.n < q.n end
        if p.k ~= q.k then return p.k < q.k end
        return p.j.id < q.j.id
    end)
    local take = {}
    for i = 1, math.min(#list, CARRY_MAX) do take[i] = list[i].j end
    local r = reqscript('ai-feat-donow').want('library', take, {whole = true, dry = a.dry_run == true or nil})
    if not a.dry_run then for _, j in ipairs(take) do ASKED[j.id] = (ASKED[j.id] or 0) + 1 end end
    return {ok = true, dry_run = a.dry_run or nil, asked = #take, first = r.first, waiting = r.waiting, left = #list - #take}
end

-- (item5) Where the free sheets lie. A sheet pressed at the screw press (or
-- made at the farmer's or the tanner's) stays in that workshop, held by it,
-- until a stockpile that takes sheets calls for it, and the craftsdwarf's
-- quire and scroll jobs don't fetch it from there (live, fort A 26 Nov: 2
-- sheets in the screw press, 65 piles and none taking sheets, every
-- make_quire order stuck at "2 left" for 28 days). out.sheets_in_shops: the
-- free sheets held by a workshop other than a craftsdwarf's (where they are
-- used), out.sheets_shop / sheets_shop_id: the workshop holding most of
-- them, out.sheet_piles: the stockpiles taking sheets (DF 53's own group).
SHEET_USERS = {Craftsdwarfs = true}

function shop_name(b)
    local okn, name = pcall(function() return df.workshop_type[b.type] end)
    name = okn and name or nil
    if name == 'Custom' then
        local okd, code = pcall(function() return df.building_def.find(b.custom_type).code end)
        name = okd and code and (CUSTOM_NAMES[code] or ('Custom:' .. code)) or name
    end
    return name
end

function sheets_held(out)
    out.sheets_in_shops, out.sheet_piles = 0, 0
    local by, names = {}, {}
    for _, it in ipairs(df.global.world.items.other.SHEET) do
        if free(it) then
            local okh, b = pcall(dfhack.items.getHolderBuilding, it)
            if okh and b and b:getType() == df.building_type.Workshop then
                local name = shop_name(b)
                if not SHEET_USERS[name] then
                    local oks, sz = pcall(function() return it:getStackSize() end)
                    local n = oks and sz or 1
                    out.sheets_in_shops = out.sheets_in_shops + n
                    by[b.id] = (by[b.id] or 0) + n
                    names[b.id] = name
                end
            end
        end
    end
    local best
    for id, n in pairs(by) do
        if not best or n > by[best] or (n == by[best] and id < best) then best = id end
    end
    if best then out.sheets_shop, out.sheets_shop_id = names[best] or '?', best end
    pcall(function()
        for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
            local okf, on = pcall(function() return sp.settings.flags.sheet end)
            if okf and on then out.sheet_piles = out.sheet_piles + 1 end
        end
    end)
end

-- (R29 W5) the fort's written works, so the books can be watched: `items`
-- every written item held (codices, written quires and scrolls; no trader's),
-- `works` the distinct works among them, `copies` the items that are no
-- artifact (a scribe's copy: the originals are artifacts), `own` the works
-- whose author is one of the fort's citizens (written here; the 25 Nov run's
-- 37 codices were all old artifacts), `scholars` the fort's scholar posts
-- filled. Live (probe 25 Nov 21:33): A 7 codices and 1 copy, B 11 and 11,
-- E 11 and 10, D none; own 0 everywhere.
local function contents_of(it)
    local ids = {}
    pcall(function()
        for _, imp in ipairs(it.improvements) do
            local ty = imp:getType()
            if ty == df.improvement_type.WRITING or ty == df.improvement_type.PAGES then
                for _, w in ipairs(imp.contents) do table.insert(ids, w) end
            end
        end
    end)
    return ids
end

function writing()
    local w = {items = 0, works = 0, copies = 0, own = 0, scholars = 0}
    local seen, citizen_hf = {}, {}
    pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens()) do
            if u.hist_figure_id ~= -1 then citizen_hf[u.hist_figure_id] = true end
            for _, o in ipairs(u.occupations) do
                if df.occupation_type[o.type] == 'SCHOLAR' then w.scholars = w.scholars + 1 end
            end
        end
    end)
    local function look(it)
        if it.flags.trader or it.flags.garbage_collect then return end
        local ids = contents_of(it)
        if #ids == 0 then return end
        w.items = w.items + 1
        if not it.flags.artifact then w.copies = w.copies + 1 end
        for _, id in ipairs(ids) do
            if not seen[id] then
                seen[id] = true
                w.works = w.works + 1
                pcall(function()
                    local wc = df.written_content.find(id)
                    if wc and citizen_hf[wc.author] then w.own = w.own + 1 end
                end)
            end
        end
    end
    pcall(function() for _, it in ipairs(df.global.world.items.other.BOOK) do look(it) end end)
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.TOOL) do
            local id = it.subtype and it.subtype.id
            if id == 'ITEM_TOOL_QUIRE' or id == 'ITEM_TOOL_SCROLL' then look(it) end
        end
    end)
    return w
end

-- (0.109.4) Why a library's scribe copies nothing (A: no copy in 4 years with paper, a post and works there): DF's own
-- copy orders, read only. b: the location (abstract_building), c: its contents. `info` false: DF keeps no order list
-- there; `made` the orders DF ever made (next_id); `open`, `claimed` (a unit has it); `at` where the originals the open
-- orders name are (shelf, inside: in its rooms on no shelf, carried, elsewhere, gone); `busy` those a job holds (one
-- never given out holds its book all the same), `forbidden`; `originals` the artifact works on its shelves and in its
-- chests; `list` the first orders; `staff` its scribes and scholars and what each does now.
COPY_LIST = 6

function doing(u)                    -- (0.118q) ai-society-study asks it, too
    local j = u.job.current_job
    if j then return tostring(df.job_type[j.job_type]) end
    local ok, ev = pcall(dfhack.units.getMainSocialEvent, u)
    if ok and ev then return tostring(df.activity_event_type[ev:getType()]) end
    return 'idle'
end

function copying(b, c)
    local out = {info = false, open = 0, claimed = 0, busy = 0, forbidden = 0, originals = 0}
    local zones, shelf = {}, {}
    for _, bid in ipairs(c.building_ids) do
        local z = df.building.find(bid)
        if z then
            table.insert(zones, z)
            for _, ib in ipairs(z.contained_buildings) do
                local bt = df.building_type[ib:getType()]
                if (bt == 'Bookcase' or bt == 'Box') and not shelf[ib.id] then
                    shelf[ib.id] = true
                    pcall(function()
                        for _, ci in ipairs(ib.contained_items) do
                            if ci.use_mode ~= df.building_item_role_type.PERM and ci.item.flags.artifact
                                    and #contents_of(ci.item) > 0 then out.originals = out.originals + 1 end
                        end
                    end)
                end
            end
        end
    end
    local function place(it)
        if not it then return 'gone' end
        if dfhack.items.getHolderUnit(it) then return 'carried' end
        local h = dfhack.items.getHolderBuilding(it)
        if h and shelf[h.id] then return 'shelf' end
        local x, y, z = dfhack.items.getPosition(it)
        for _, r in ipairs(x and zones or {}) do
            if z == r.z and x >= r.x1 and x <= r.x2 and y >= r.y1 and y <= r.y2 then return 'inside' end
        end
        return 'elsewhere'
    end
    pcall(function()
        local info = b.scribeinfo
        if not info then return end
        out.info, out.made = true, info.next_id
        for _, o in ipairs(info.scribejobs) do
            if df.abstract_building_order_type[o.type] == 'COPY_ITEM' then
                out.open = out.open + 1
                local e = {item = o.target_id, work = o.relevant_id}
                if o.unit_id ~= -1 then out.claimed, e.unit_id = out.claimed + 1, o.unit_id end
                pcall(function()
                    local it = df.item.find(o.target_id)
                    e.at = place(it)
                    out.at = out.at or {}
                    out.at[e.at] = (out.at[e.at] or 0) + 1
                    if it and it.flags.in_job then out.busy, e.busy = out.busy + 1, true end
                    if it and it.flags.forbid then out.forbidden, e.forbidden = out.forbidden + 1, true end
                end)
                if out.open <= COPY_LIST then
                    pcall(function() e.title = dfhack.df2utf(df.written_content.find(o.relevant_id).title) end)
                    out.list = out.list or {}
                    table.insert(out.list, e)
                end
            end
        end
    end)
    pcall(function()
        for _, o in ipairs(b.occupations) do
            local post = df.occupation_type[o.type]
            local u = (post == 'SCRIBE' or post == 'SCHOLAR') and o.unit_id ~= -1 and df.unit.find(o.unit_id)
            if u then
                local e = {post = post, unit_id = u.id}
                pcall(function() e.doing = doing(u) end)
                pcall(function() e.hauls = u.status.labors[df.unit_labor.HAUL_ITEM] == true end)
                out.staff = out.staff or {}
                table.insert(out.staff, e)
            end
        end
    end)
    return out
end
