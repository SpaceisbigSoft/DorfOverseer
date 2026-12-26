-- ai-minds-ledger (0.118 minds): DF's own account of what each thought did to a dwarf's stress. Read only.
--
-- personality.debug (df.personality.xml, personality_debugst) holds two sums for each thought since he came: total_circ_stress,
-- and total_circ_memory_stress for the times it only came back to him. The seventh and eighth games (492 rows of ai-minds-moves):
-- total_distress_gain - total_eustress_gain is his stress to the unit, but for what he brought with him. So nothing has to be
-- guessed any more from strength and divider, which misled us: the euphoria of drink stands there with a strength of 100 and
-- eased next to nothing, and a bad memory that came back costs 5,000 at once while the thought itself reads strength 0.
-- That these two arrays add up to the same is not seen yet: the first report shows it.
--   sums(p)            {[thought's number] = {at once, from memory}}, only those that are not 0; nil: unread
--   list(a, b, most)   from a (nil: from nothing) to b, the largest first: {{t = thought, v = change, again = of it from memory}}
--@ module = true

local function numbers(p, field, out, at)
    -- (`ipairs`, as every array of the game here: from 0, by place; the enum's first is None = -1)
    for i, v in ipairs(p.debug[field]) do
        if v ~= 0 then
            local e = out[i] or {0, 0}
            out[i], e[at] = e, v
        end
    end
end

function sums(p)
    local out = {}
    local ok = pcall(function()
        numbers(p, 'total_circ_stress', out, 1)
        numbers(p, 'total_circ_memory_stress', out, 2)
    end)
    return ok and out or nil
end

function list(a, b, most)
    if not b then return nil end
    local rows, seen = {}, {}
    local function take(i)
        if seen[i] then return end
        seen[i] = true
        local x, y = a and a[i] or {0, 0}, b[i] or {0, 0}
        local now, again = y[1] - x[1], y[2] - x[2]
        if now ~= 0 or again ~= 0 then
            local name = type(i) == 'string' and i or df.unit_thought_type[i]
            table.insert(rows, {t = tostring(name or i), v = now + again, again = again ~= 0 and again or nil})
        end
    end
    for i in pairs(b) do take(i) end
    for i in pairs(a or {}) do take(i) end
    table.sort(rows, function(x, y)
        if math.abs(x.v) ~= math.abs(y.v) then return math.abs(x.v) > math.abs(y.v) end
        return x.t < y.t
    end)
    while #rows > most do table.remove(rows) end
    return rows
end

-- a group's weeks added up: into[t] = {v, again}
function add(into, rows)
    for _, r in ipairs(rows or {}) do
        local e = into[r.t] or {0, 0}
        into[r.t] = e
        e[1], e[2] = e[1] + r.v, e[2] + (r.again or 0)
    end
end

-- the `most` that weighed most and the `most` that eased most, each by head of the group: {up = {{t, v, again}}, down = {...}}
function by_head(into, n, most)
    local up, down = {}, {}
    for t, e in pairs(into) do
        local r = {t = t, v = math.floor(e[1] / n + 0.5), again = e[2] ~= 0 and math.floor(e[2] / n + 0.5) or nil}
        if r.v > 0 then table.insert(up, r) elseif r.v < 0 then table.insert(down, r) end
    end
    local function cut(rows)
        table.sort(rows, function(x, y)
            if math.abs(x.v) ~= math.abs(y.v) then return math.abs(x.v) > math.abs(y.v) end
            return x.t < y.t
        end)
        while #rows > most do table.remove(rows) end
        return rows
    end
    return {up = cut(up), down = cut(down)}
end
