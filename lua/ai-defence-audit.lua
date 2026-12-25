-- ai-defence-audit (0.110 3.8): what of the defence can really be got to.
--
-- Fort A's cavern drawbridge stood ordered for 1,810 days (y252-258, `reach: false`). The way's hatch is opened
-- for its builders only where no fort level joins the stair under it; ai-cavern-way's column_joins counted any
-- floor beside the stair (z159, x100 y160), walkable or not, so nobody ever opened it. Here a join counts only
-- when a dwarf can walk there: the tile beside the stair and the stair's own tile on that level both in the
-- walk area where most citizens stand.
--
--   walked(joins, top)   the joins that count. Not known (no citizens, no walk data): all of them, as before.
--   switch(name)         a package's switch, as the brain last set it (never set: DEFAULT; only the audit is on)
--   set_switches(t)
-- What waits and why is told by the brain (planner_defence_audit) from the report's own sections.
--@ module = true

local U = reqscript('ai-util')

SWITCH_KEY = 'ai-overseer/defence-switches'

function switches()
    local ok, d = pcall(U.site_get, SWITCH_KEY, {})
    return ok and type(d) == 'table' and d or {}
end
DEFAULT = {audit = true}
NAMES = {'audit', 'refuge', 'line', 'archers', 'breach', 'sneaks'}
function switch(name)
    local v = switches()[name]
    if v == nil then return DEFAULT[name] == true end
    return v == true
end
function all()                -- what holds now, by name
    local out = {}
    for _, k in ipairs(NAMES) do out[k] = switch(k) end
    return out
end
function set_switches(t, dry)
    local d, changed = switches(), {}
    for k, v in pairs(type(t) == 'table' and t or {}) do
        if type(k) == 'string' and #k <= 20 and type(v) == 'boolean' and (d[k] == nil and DEFAULT[k] == true or d[k] == true) ~= v then
            d[k] = v
            table.insert(changed, k)
        end
    end
    if #changed > 0 and not dry then U.site_put(SWITCH_KEY, d) end
    table.sort(changed)
    return {ok = true, dry_run = dry or nil, changed = changed}
end

function group_of(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or nil
end

-- the walk area most citizens stand in, or nil
function home_group()
    local n, best = {}, nil
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local g = group_of(u.pos.x, u.pos.y, u.pos.z)
            if g and g ~= 0 then
                n[g] = (n[g] or 0) + 1
                if not best or n[g] > n[best] then best = g end
            end
        end
    end)
    return best
end

function walked(joins, top)
    if #joins == 0 or not switch('audit') then return joins end
    local home = home_group()
    if not home then return joins end
    local out = {}
    for _, j in ipairs(joins) do
        local side, stair = group_of(j.x, j.y, j.z), group_of(top.x, top.y, j.z)
        if side == nil or stair == nil or side == home and stair == home then table.insert(out, j) end
    end
    return out
end
