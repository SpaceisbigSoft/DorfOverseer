-- A second, independently linked shutoff on a high intake.
--@ module = true
VERSION_MARK = '0.110.0'

EXTRA_MECHANISMS = 4

function site(path, first, z, holds)
    local past_first = false
    for i = 1, #path - 1 do
        local p = path[i]
        if past_first and math.max(math.abs(p.x - first.x), math.abs(p.y - first.y)) >= 3 and holds(i) then
            return {x = p.x, y = p.y, z = z}
        end
        if p.x == first.x and p.y == first.y then past_first = true end
    end
end

function prepare(ctx, state, dry)
    if state.phase == 'single' or state.gate then return end
    if not ctx.eligible() then
        if not dry then state.phase = 'single' end
        return
    end
    local gate, lever = ctx.choose()
    if not gate or not lever then
        if not dry then
            state.phase, state.need, state.waived = 'single', nil, true
            state.why = 'the dry intake has no separated gate or free lever site'
        end
        return
    end
    local available = ctx.count()
    if available < EXTRA_MECHANISMS then
        if not dry then state.phase, state.need = 'parts', EXTRA_MECHANISMS - available end
        if ctx.urgent() then
            if not dry then state.phase, state.need, state.waived = 'single', nil, true end
            return
        end
        return 'the second floodgate wants 4 free mechanisms'
    end
    if dry then return 'a second floodgate and its lever would be placed' end
    state.gate, state.lever, state.phase, state.need = gate, lever, 'building', nil
end

local function change(ctx, gate, lever, shut)
    if shut and lever and ctx.cancel then ctx.cancel(lever) end
    if not gate or gate.closed == nil or not lever or not ctx.linked(gate.id, lever) then
        return false, 'an intake floodgate or its lever link is missing'
    end
    if gate.moving then
        return gate.moving == (shut and 'closing' or 'opening'), 'an intake floodgate is moving'
    end
    if gate.closed == shut then return true end
    return ctx.set(lever, shut)
end

function prove(ctx, state, dry)
    local first, l1 = ctx.read(1)
    local second, l2 = ctx.read(2)
    if not first or not second or not l1 or not l2 or l1 == l2
        or not (ctx.linked(first.id, l1) and ctx.linked(second.id, l2)) then
        return 'waiting for both independent floodgate links'
    end
    local key = ('%d:%d/%d:%d'):format(first.id, l1, second.id, l2)
    local phase = state.key == key and state.test or nil
    if phase == 5 and state.proven then return end
    if dry then return 'the two floodgates must be tried before the plug is dug' end
    if not phase then
        if first.closed ~= true or second.closed ~= true or first.moving or second.moving then
            change(ctx, first, l1, true)
            change(ctx, second, l2, true)
            return 'both floodgates must be shut before testing either one'
        end
        phase = 1
    end
    local i = phase
    local target, lever, other, other_lever = first, l1, second, l2
    if i >= 3 then target, lever, other, other_lever = second, l2, first, l1 end
    state.key, state.test, state.proven = key, i, nil
    if other.closed ~= true or other.moving then
        change(ctx, other, other_lever, true)
        return 'the other floodgate must stay shut while one is tried'
    end
    local shut = i % 2 == 0
    if target.closed == shut and not target.moving then
        state.test = i + 1
        if state.test == 5 then state.proven = true; return end
    else
        change(ctx, target, lever, shut)
    end
    return 'trying both intake floodgates with the source plug still in'
end

-- Open the backup first. For a shutdown, try both even if one fails.
function move(ctx, shut)
    local a, l1 = ctx.read(1)
    local b, l2 = ctx.read(2)
    if not shut then
        if not a or not l1 or not ctx.linked(a.id, l1) then
            return false, 'the first intake gate has no linked lever'
        end
        local ok, why = change(ctx, b, l2, false)
        if not ok then return false, why end
        ok, why = change(ctx, a, l1, false)
        if not ok then change(ctx, b, l2, true) end
        return ok, why
    end
    local one, why1 = change(ctx, a, l1, true)
    local two, why2 = change(ctx, b, l2, true)
    return one and two, not one and why1 or not two and why2 or nil
end

local function point(p, z)
    return {x = p.x, y = p.y, z = z or p.z}
end

local function supply(kind, p)
    if kind == 'cistern' then
        local z = p.intake_z or p.cistern.z
        return point(p.water, z), point(p.floodgate, z), p.well, p.tunnel_path, p
    end
    local room = {x1 = p.x - 2, y1 = p.y - 2, x2 = p.x + 2, y2 = p.y + 2}
    local layout = {tunnel_path = p.tunnel, cistern = room}
    return point(p.water, p.zr), point(p.gate, p.zr), {x = p.x, y = p.y, z = p.zw}, p.tunnel, layout
end

local function lowest(B, well)
    local z = well.z
    for _, p in ipairs(B.citizen_positions()) do z = math.min(z, p.z) end
    local groups = B.citizen_groups()
    local floors = B.load_floors()
    for _, floor in ipairs(floors and floors.floors or {}) do
        local stair = floor.stair
        if stair and floor.z < z and groups[B.walk_group(stair.x, stair.y, floor.z)] then z = floor.z end
    end
    return z
end

local function building(W, at, kind)
    local b = at and W.building(at.x, at.y, at.z, kind)
    if b and b.built and kind == 'Floodgate' then b.moving = W.gate_moving(b.id) end
    return b
end

local function controls(B, d, first, gate, lever, instant)
    local W, G = reqscript('ai-waterworks'), reqscript('ai-gates')
    local links
    return {
        read = function(which)
            local g, id
            if which == 1 then
                g, id = building(W, first, 'Floodgate'), d.lever_id
            else
                g = building(W, gate, 'Floodgate')
                local l = building(W, lever, 'Trap')
                id = l and l.built and l.id
            end
            return g and g.built and g or nil, id
        end,
        linked = function(id, lever_id)
            links = links or G.lever_links()
            local linked = false
            for gate_id, levers in pairs(links or {}) do
                for _, lid in ipairs(levers) do
                    if lid == lever_id then
                        if id ~= gate_id then return false end
                        linked = true
                    end
                end
            end
            return linked
        end,
        cancel = B.cancel_lever_pulls,
        set = function(lever_id, shut) return B.pull(lever_id, instant or shut) end,
    }
end

-- Install and prove the second gate while the intake still stands dry.
function before_plug(kind, B, d, dry)
    local p, state = d.plan, d.second
    if not state or state.phase == 'single' then return end
    local src, first, well, path, layout = supply(kind, p)
    local W, G = reqscript('ai-waterworks'), reqscript('ai-gates')
    if not state.gate then
        local ctx = {
            eligible = function()
                return reqscript('ai-water-safe-works').body(src).top > lowest(B, well)
            end,
            count = function() return #G.free_mechanisms(EXTRA_MECHANISMS, point(p.lever, well.z)) end,
            urgent = function() return reqscript('ai-cistern-drain').urgent(B) end,
            choose = function()
                local at = site(path, first, src.z, function(i)
                    local t = path[i]
                    return (not p.seal or t.x ~= p.seal.x or t.y ~= p.seal.y) and B.cistern_gate_holds(layout, i)
                end)
                local lever = B.cistern_lever_spot(well.x, well.y, well.z, p.lever)
                return at, lever
            end,
        }
        local why = prepare(ctx, state, dry)
        if state.waived and not dry then p.check_stuck = true end
        if why or not state.gate then return why end
    end
    local plug = B.tile_info(p.plug.x, p.plug.y, src.z)
    if not plug or plug.shape ~= 'WALL' or plug.liquid then
        return 'the intake plug must stay in place while the gates are tried'
    end
    local gate, lever = building(W, state.gate, 'Floodgate'), building(W, state.lever, 'Trap')
    local ctx = controls(B, d, first, state.gate, state.lever, true)
    for _, cell in ipairs(path) do
        local tile = B.tile_info(cell.x, cell.y, src.z)
        if not tile or tile.liquid then
            if not dry then move(ctx, true) end
            return 'the intake must be dry while the gates are tried'
        end
    end
    if state.phase == 'removing' then
        if gate then
            if not dry and gate.id == state.gate_id then W.remove_building(gate.id) end
            return 'the unlinked second floodgate is being removed for an urgent fill'
        end
        if not dry then state.phase, state.need, p.check_stuck = 'single', nil, true end
        return
    end
    local needs_access = not (gate and gate.built and lever and lever.built and ctx.linked(gate.id, lever.id))
    if needs_access then
        local main, lever_id = ctx.read(1)
        if not main or main.closed ~= false or main.moving then
            if not dry then change(ctx, main, lever_id, false) end
            return 'opening the intake for the workers who build and link the second gate'
        end
    end
    for _, part in ipairs({{lever, state.lever, 'Tl'}, {gate, state.gate, 'x'}}) do
        if not part[1] then
            local at = part[2]
            if not dry then
                if not B.designate({{x = at.x, y = at.y, text = part[3]}}, at.z, 'build') then
                    return 'the game would not place the second floodgate or its lever'
                end
                if part[3] == 'x' then
                    local placed = building(W, at, 'Floodgate')
                    state.gate_id = placed and placed.id
                end
            end
            return 'placing the second floodgate and its own lever'
        end
        if not part[1].built then return 'the second floodgate and its lever are being built' end
    end
    if not ctx.linked(gate.id, lever.id) then
        if not dry then
            local link = G.link_lever(lever.id, gate.id, false)
            if link.mechanisms_needed then
                state.need = link.mechanisms_needed - (link.free_mechanisms or 0)
                if state.gate_id == gate.id and reqscript('ai-cistern-drain').urgent(B) then
                    state.phase = 'removing'
                    W.remove_building(gate.id)
                    return 'the unlinked second floodgate is being removed for an urgent fill'
                end
            end
        end
        return 'linking the second floodgate to its own lever'
    end
    if B.units_on_tiles(path, src.z) > 0 then return 'waiting for everyone to leave the intake before testing the gates' end
    local why = prove(ctx, state, dry)
    if not why and not dry then
        p.gate2, p.lever2, state.phase, state.need = state.gate, state.lever, 'proved', nil
    end
    return why
end

function report(B, d, out)
    local state = d.second
    out.second_gate, out.second_need, out.second_why = state.phase, state.need, state.why
    if state.phase == 'building' and state.gate then
        local at = state.gate
        local g = reqscript('ai-waterworks').building(at.x, at.y, at.z, 'Floodgate')
        if not g or not g.built then
            local free, reserved = B.count_items('FLOODGATE')
            out.second_floodgate = free == 0 and reserved == 0 or nil
        end
    end
end

function operate(kind, B, d, shut, instant)
    local p = d.plan
    local _, first = supply(kind, p)
    return move(controls(B, d, first, p.gate2, p.lever2, instant), shut)
end

function state_of(p)
    local W = reqscript('ai-waterworks')
    local b = building(W, p.gate2, 'Floodgate')
    if not b or not b.built or b.closed == nil then return 'missing' end
    return b.moving or (b.closed and 'shut' or 'open')
end

function open_or_moving(p)
    local state = state_of(p)
    return state == 'open' or state == 'opening' or state == 'closing'
end
