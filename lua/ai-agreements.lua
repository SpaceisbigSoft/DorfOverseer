-- ai-agreements (0.111, 4.2): on the liaison's Requests screen, which metals and which stones.
--
-- DF's screen has one tab for all metal bars and one for all stone; ticking a whole tab asks for lead and slate as
-- loudly as for steel and flux. The tab's list is one priority a row, the rows in the order of the merchants' own
-- civilisation's resources (metals, stones: inorganic indices). Used only when the two lists are of one length.
--@module = true

LISTS = {MetalBars = 'metals', Stone = 'stones'}

local function token(raw) return tostring(raw.id) end

local function is_flux(raw)
    for _, c in ipairs(raw.material.reaction_class) do if c.value == 'FLUX' then return true end end
    return false
end

local function is_iron_ore(raw)
    for _, m in ipairs(raw.metal_ore.mat_index) do
        local bar = df.inorganic_raw and df.inorganic_raw.find and df.inorganic_raw.find(m) or df.global.world.raws.inorganics.all[m]
        if bar and token(bar) == 'IRON' then return true end
    end
    return false
end

-- {[k] = true} (k from 1): the rows of a tab to tick. nil: the rows can't be told apart.
function rows(cat, n, civ, names)
    local ok, out = pcall(function()
        local list = df.historical_entity.find(civ).resources[LISTS[cat]]
        if #list ~= n or n == 0 then return nil end
        local want, set = {}, {}
        for _, name in ipairs(names or {}) do want[tostring(name)] = true end
        for k = 1, n do
            local mi = dfhack.matinfo.decode(0, list[k - 1])
            local raw = mi and mi.inorganic
            if raw and (want[token(raw)] or cat == 'Stone' and ((want.FLUX and is_flux(raw)) or (want.ORE_IRON and is_iron_ore(raw)))) then
                set[k] = true
            end
        end
        return set
    end)
    return ok and out or nil
end

-- Tick by name: the tabs named here, and which are left to the plain tick. a = the answer's {metals, stones, first, wishes}.
-- tick(i, k, prio): sets one row's priority. Returns how many were ticked, {category = true} of those dealt with.
function tick(tabs, prios, civ, a, first_prio, prio)
    local n, done = 0, {}
    for cat, names in pairs({MetalBars = a.metals, Stone = a.stones}) do
        if type(names) == 'table' then
            for i, name in ipairs(tabs) do
                if name == cat and prios[i] then
                    local list, asked = prios[i], nil
                    for _, w in ipairs(type(a.wishes) == 'table' and a.wishes or {}) do if w == cat then asked = prio end end
                    for _, w in ipairs(type(a.first) == 'table' and a.first or {}) do if w == cat then asked = first_prio end end
                    local set = asked and rows(cat, #list, civ, names)
                    done[cat] = true
                    -- which row is which not known, or none of them made here: every metal at the plain priority, no stone
                    if asked and cat == 'MetalBars' and (set == nil or next(set) == nil) then
                        set, asked = {}, prio
                        for k = 1, #list do set[k] = true end
                    end
                    for k in pairs(set or {}) do
                        if (list[k] or 0) == 0 then list[k] = asked; n = n + 1 end
                    end
                end
            end
        end
    end
    return n, done
end
