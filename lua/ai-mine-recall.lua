--@ module = true
-- Pure mining recall. The caller owns the ground, the game reads and the saved list.
VERSION_MARK = '0.110.0'

function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end

local function spot(p) return {x = p.x, y = p.y, z = p.z} end

local function same(a, b)
    return a.dig == b.dig and a.marked == b.marked and (a.priority or 0) == (b.priority or 0)
end

function inspect(ground, game)
    local on, out = {}, {folk = {}}
    for _, p in ipairs(ground.tiles) do on[key(p)] = true end
    local folk = game.folk()
    if not folk then return {ok = false, error = 'the miners could not be read'} end
    for _, p in ipairs(folk) do
        if on[key(p)] then
            local route, why = game.route(p, ground.home, ground)
            local row = {id = p.id, name = p.name, pos = spot(p), wounded = p.wounded,
                         carrying = p.carrying, route = route, why = why}
            -- Nine ticks per tile is a guess when the dwarf's speed could not be read.
            if route then row.ticks = math.ceil(#route * (p.step_ticks or 9)) end
            out.folk[#out.folk + 1] = row
        end
    end
    out.ok = true
    return out
end

local function fail(why) return {ok = false, error = why} end

function recall(ground, game, saved)
    local rows, seen, pending = {}, {}, {}
    for _, row in ipairs(saved) do
        rows[#rows + 1], seen[key(row.pos)] = row, row
    end
    for _, p in ipairs(ground.tiles) do
        local k, mark, busy = key(p), game.mark(p)
        if not mark then return fail('a dig mark could not be read') end
        local prior = seen[k]
        if mark.dig ~= 0 and not busy and (not prior or same(prior.mark, mark)) then
            if not prior then
                prior = {pos = spot(p), mark = mark}
                rows[#rows + 1], seen[k] = prior, prior
            end
            pending[#pending + 1] = prior
        end
    end
    if #pending == 0 then return {ok = true, marks = #rows} end
    if not game.save(rows) then return fail('the dig marks could not be saved') end
    for _, row in ipairs(pending) do
        if not game.write(row.pos, {dig = 0}, true) then return fail('a dig mark could not be cleared') end
    end
    return {ok = true, marks = #rows}
end

function restore(game, saved)
    local pending = {}
    for _, row in ipairs(saved) do
        local mark, busy = game.mark(row.pos)
        if not mark or busy then return fail('a former dig mark could not be read') end
        if mark.dig == 0 and game.safe(row.pos, row.mark) then
            pending[#pending + 1] = row
        elseif not same(mark, row.mark) then
            return fail('the ground for a former dig mark has changed')
        end
    end
    for _, row in ipairs(pending) do
        if not game.write(row.pos, row.mark) then return fail('a dig mark could not be restored') end
    end
    if #saved > 0 and not game.save({}) then return fail('the recall list could not be cleared') end
    return {ok = true, marks = #saved}
end
