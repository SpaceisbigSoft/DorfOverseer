--@ module = true
VERSION_MARK = '0.110.0'

local B = reqscript('ai-bans')
local MAX_ROWS, MAX_CONTENTS, MAX_DEPTH = 8192, 2048, 32
local UNREAD = 'unread trade goods or contents'
local BIN_TYPES = {BIN = true, BARREL = true, BOX = true, BAG = true}
local DEPOT_FLAGS = {'artifact', 'forbid', 'owned', 'hostile', 'removed', 'garbage_collect', 'dump'}

local function item_id(item)
    local id = item.id
    assert(math.type(id) == 'integer' and id >= 0)
    return id
end

local function rows(trade, side)
    local goods, flags = trade.good[side], trade.goodflag[side]
    local index = {}
    assert(#goods == #flags and #goods <= MAX_ROWS)
    for i = 0, #goods - 1 do
        local it, flag = goods[i], flags[i]
        assert(type(flag.selected) == 'boolean')
        local read, id = pcall(item_id, it)
        assert(read or not flag.selected)
        if read then
            assert(index[id] == nil)
            index[id] = {item = it, flag = flag, idx = i}
        end
    end
    return index
end

local function check_item(ctx, item)
    local flags = item.flags
    if flags.trader ~= false or type(flags.artifact) ~= 'boolean' or type(flags.forbid) ~= 'boolean' then
        return UNREAD
    end
    for _, flag in ipairs(DEPOT_FLAGS) do
        if flags[flag] then return 'protected trade good' end
    end
    if df.general_ref_type and dfhack.items.getGeneralRef
            and dfhack.items.getGeneralRef(item, df.general_ref_type.IS_ARTIFACT) then return 'protected trade good' end
    local key = B.sale_key(item)
    if not key then return UNREAD end
    if B.banned_by(ctx.bans, key) then return 'export ban' end
    if B.banned_by(ctx.kept, key) then return 'kept trade kind' end
    if ctx.risk then
        local risky = ctx.risk(item)
        if risky == nil then return UNREAD end
        if risky then return 'export risk' end
    end
    if ctx.policy then return ctx.policy(item) end
end

local function parent_of(ctx, item)
    local id = item_id(item)
    if ctx.parents[id] ~= nil then return ctx.parents[id] or nil end
    local parent = dfhack.items.getContainer(item)
    if df.general_ref_type then
        local ref_id
        for _, ref in ipairs(item.general_refs) do
            if ref:getType() == df.general_ref_type.CONTAINED_IN_ITEM then
                assert(ref_id == nil and math.type(ref.item_id) == 'integer')
                ref_id = ref.item_id
            end
        end
        assert(ref_id == (parent and item_id(parent) or nil))
    end
    ctx.parents[id] = parent or false
    return parent
end

local function children(ctx, item)
    local id = item_id(item)
    if ctx.contents[id] then return ctx.contents[id] end
    local contents = dfhack.items.getContainedItems(item)
    assert(#contents < MAX_CONTENTS)
    local ids = {}
    for _, child in ipairs(contents) do
        local cid = item_id(child)
        assert(not ids[cid] and parent_of(ctx, child) == item)
        ids[cid] = true
    end
    if df.general_ref_type then
        for _, ref in ipairs(item.general_refs) do
            if ref:getType() == df.general_ref_type.CONTAINS_ITEM then
                assert(ids[ref.item_id])
                ids[ref.item_id] = nil
            end
        end
        assert(next(ids) == nil)
    end
    ctx.contents[id] = contents
    return contents
end

local function check_cached(ctx, item, id)
    if ctx.held[id] == nil then ctx.held[id] = check_item(ctx, item) or false end
    return ctx.held[id] or nil
end

local function subtree(ctx, item, visit, seen, depth, budget)
    local id = item_id(item)
    assert(not seen[id] and depth < MAX_DEPTH and budget[1] < MAX_CONTENTS and os.clock() < ctx.deadline)
    seen[id], budget[1] = true, budget[1] + 1
    visit(item, id)
    for _, child in ipairs(children(ctx, item)) do
        subtree(ctx, child, visit, seen, depth + 1, budget)
    end
end

-- A container contributes itself and all its children. A selected child has its own row and no selected ancestor.
local function shipment(ctx, item, picking)
    local shape, seen, budget = {}, {}, {0}
    local reason
    subtree(ctx, item, function(it, id)
        shape[#shape + 1] = id
        reason = reason or check_cached(ctx, it, id)
    end, seen, 0, budget)
    if reason then return nil, reason end
    local row = ctx.rows[item_id(item)]
    assert(row and row.item == item)
    local parent = parent_of(ctx, item)
    assert(type(row.flag.contained) == 'boolean' and row.flag.contained == (parent ~= nil))
    if picking and (#shape > 1 or BIN_TYPES[df.item_type[item:getType()]]) then return nil, 'whole container' end
    if parent and #shape > 1 then return nil, 'contained container' end
    local ancestors, child = {}, item
    while parent do
        local id = item_id(parent)
        local ancestor = ctx.rows[id]
        assert(not seen[id] and #ancestors < MAX_DEPTH and ancestor and ancestor.item == parent)
        seen[id] = true
        if not picking and ancestor.flag.selected then return nil, 'selected ancestor' end
        local found = false
        for _, sibling in ipairs(children(ctx, parent)) do
            budget[1] = budget[1] + 1
            assert(budget[1] < MAX_CONTENTS and os.clock() < ctx.deadline)
            if sibling == child then
                assert(not found)
                found = true
            elseif not ctx.mixed then
                local clear = true
                subtree(ctx, sibling, function(it, sibling_id)
                    if check_cached(ctx, it, sibling_id) then clear = false end
                end, {}, 0, budget)
                if not clear then return nil, 'mixed container' end
            end
        end
        assert(found)
        ancestors[#ancestors + 1] = id
        child, parent = parent, parent_of(ctx, parent)
        assert(type(ancestor.flag.contained) == 'boolean' and ancestor.flag.contained == (parent ~= nil))
    end
    table.sort(shape)
    return table.concat(shape, ',') .. '/' .. table.concat(ancestors, ',')
end

function context(trade, opts, policy)
    local bans = B.sale_bans()
    if not bans then return nil, 'unread export mandates' end
    local ok, index = pcall(rows, trade, 1)
    if not ok then return nil, UNREAD end
    return {rows = index, bans = bans, kept = B.kept_kinds(), mixed = opts.trade_mixed_bin_on == true,
            deadline = os.clock() + 0.25, parents = {}, contents = {}, held = {},
            risk = #bans > 0 and B.sale_risk() or nil, policy = policy}
end

function check(ctx, item, picking)
    local ok, shape, why = pcall(shipment, ctx, item, picking)
    if not ok then return nil, UNREAD end
    return shape, why
end

function record(trade, buys, pays)
    local ok, plan = pcall(function()
        local expect = {[0] = {}, [1] = {}}
        for side, goods in pairs({[0] = buys, [1] = pays}) do
            local idx = rows(trade, side)
            for _, good in ipairs(goods) do
                assert(idx[good.id] and idx[good.id].idx == good.idx)
                expect[side][good.id] = {idx = good.idx, shape = good.shape}
            end
        end
        return {trade = trade, mer = trade.mer, expect = expect}
    end)
    return ok and plan or nil
end

function same_screen(plan, trade)
    return plan and plan.trade == trade and plan.mer == trade.mer
end

function offer(item, idx, shape, mer, txt, weigh)
    local ok, row = pcall(function()
        local value = dfhack.items.getValue(item, mer)
        local name = dfhack.items.getDescription(item, 0, true)
        assert(type(value) == 'number' and math.tointeger(value) and value >= 0 and type(name) == 'string')
        return {idx = idx, id = item_id(item), shape = shape, value = value, weight = weigh(item), name = (txt or tostring)(name)}
    end)
    return ok and row or nil
end

function meal_count(item)
    local ok, count = pcall(function() return item:getStackSize() end)
    if ok and math.type(count) == 'integer' and count > 0 then return count end
end

function policy(trade, opts, F, helpers)
    local reserved, unavailable = {}, {}
    local terms = F and F.TERMS or {}
    local function free(it)
        return helpers.U.item_free(it, {held = true, in_building = true})
    end
    local function reserve(kind, fn)
        local ok = pcall(fn)
        if not ok then unavailable[kind] = true end
    end
    if (tonumber(opts.keep_cups) or 0) > 0 then
        reserve(df.item_type.GOBLET, function()
            for _, it in ipairs(helpers.home_cups(opts.keep_cups, free)) do reserved[item_id(it)] = true end
        end)
    end
    if (terms.keep_gems or 0) > 0 then
        reserve(df.item_type.SMALLGEM, function()
            local left = terms.keep_gems
            for _, it in ipairs(df.global.world.items.other.SMALLGEM) do
                if free(it) then
                    reserved[item_id(it)] = true
                    left = left - 1
                    if left == 0 then break end
                end
            end
        end)
    end
    local ok, customs = pcall(reqscript, 'ai-feat-trade')
    customs = F or (ok and customs or nil)
    local bad = customs and customs.objects_to(trade.mer)
    local function permits(it)
        local typ = it:getType()
        if unavailable[typ] then return UNREAD end
        if reserved[item_id(it)] or opts.keep_trinkets and helpers.TRINKET_TYPES[df.item_type[typ]] then
            return 'protected trade good'
        end
        if opts.keep_treasures then
            local kept = helpers.treasure(it, true)
            if kept == nil then return UNREAD end
            if kept then return 'protected trade good' end
        end
        local craft = helpers.GOOD_TYPE[typ] == true
        local usual = craft and helpers.trade_material(it)
        if F then
            usual = F.may_give(it, usual, bad, craft)
        elseif usual and bad then
            usual = not (bad.wood and customs.has_wood(it) or bad.animal and customs.has_animal(it))
        end
        if not usual then return 'goods outside the trade terms' end
    end
    local left = {}
    local function allowance(it)
        local kind = F and F.sold_as(it)
        if not kind then return true end
        local count = 1
        if kind == 'meals' then count = meal_count(it) end
        if count == nil then return nil, 'unread meal count' end
        left[kind] = (left[kind] or terms[kind] or 0) - count
        return left[kind] >= 0
    end
    return permits, allowance
end

-- Re-read the selection and shipment in the same callback as the click.
function selected(trade, opts, plan, counter, policy, allowance)
    local ctx, why = context(trade, opts, policy)
    if not ctx then return why end
    local ok, failure = pcall(function()
        for side = 0, 1 do
            local index = side == 1 and ctx.rows or rows(trade, side)
            local selected_count = 0
            for id, row in pairs(index) do
                local expected = plan and plan.expect[side][id]
                if not row.flag.selected then
                    if expected then return 'trade selection changed' end
                else
                    selected_count = selected_count + 1
                    if plan and not (expected and expected.idx == row.idx or counter and side == 1 and not expected) then
                        return 'trade selection changed'
                    end
                    if side == 1 then
                        local shape, reason = check(ctx, row.item, false)
                        if not shape then return reason end
                        if expected and shape ~= expected.shape then return 'trade contents changed' end
                        if allowance then
                            local allowed, reason = allowance(row.item)
                            if not allowed then return reason or 'trade allowance exceeded' end
                        end
                    end
                end
            end
            if selected_count == 0 then return 'trade selection changed' end
            for id in pairs(plan and plan.expect[side] or {}) do
                if not index[id] then return 'trade selection changed' end
            end
        end
    end)
    return ok and failure or (not ok and UNREAD or nil)
end
