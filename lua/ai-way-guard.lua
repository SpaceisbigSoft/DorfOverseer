-- (fix2way, 29 Nov) The cavern way's gate opened for its drawbridge's builders
-- (ai-cavern-way open_for_bridge, kept under 60 KB): when it may open, and
-- for how long.
--
-- The 0.105.141 re-verification: with Shoreperplex loose in Cavern1 and the
-- caverns not sealed (the recall's wait, a seal that can't lock, a lure
-- holding the way's door), the gate opened for the builders, the gate rules
-- shut it ("Shoreperplex is in the caverns"), and it opened again the next
-- cycle: open and shut on alternate cycles with a beast about. Now:
--   * blocked(st): no opening while an uncaged great beast stands on a
--     cavern tile (any layer: the caverns aren't sealed against it yet) or a
--     lure holds the way's door open;
--   * an opening lasts at most OPEN_MAX_TICKS (about 2 game days) while the
--     build or link isn't done (over(): the way shuts it, paused), then the
--     next opening waits REOPEN_AFTER_TICKS (paused_wait()).
--
--   blocked(st, beasts, held)   why the gate may not open for the builders, or nil
--   over(d, t)                  true: the builders' opening has lasted long enough
--   paused_wait(d, t)           why the next opening waits, or nil
--@module = true

OPEN_MAX_TICKS = 2 * 1200        -- the builders' opening at most this long at a stretch
REOPEN_AFTER_TICKS = 2 * 1200    -- then shut this long before the next opening

-- (verifier 141, third pass) unreadable = can't tell: blocked (fail closed)
local function beasts_now()
    local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
    if ok and type(l) == 'table' then return l end
    return nil
end

local function held_now()
    local ok, h = pcall(function() return reqscript('ai-lure').held_open() end)
    if ok and type(h) == 'table' then return h end
    return nil
end

-- beasts: ai-lure great_beasts() rows; held: ai-lure held_open() (both read
-- here when nil). st: ai-cavern-way's status (its door).
function blocked(st, beasts, held)
    beasts = beasts or beasts_now()
    if beasts == nil then return 'the great beasts can\'t be read: the drawbridge\'s builders wait' end
    for _, b in ipairs(beasts) do
        if type(b) == 'table' and b.cavern and not b.caged then
            return ('%s is in the caverns: the drawbridge\'s builders wait'):format(tostring(b.name or 'a great beast'))
        end
    end
    local door = type(st) == 'table' and st.door and st.door.id
    if door then
        held = held or held_now()
        if held == nil then return 'the lure\'s doors can\'t be read: the drawbridge\'s builders wait' end
    end
    if door and held[door] then
        return 'a lure holds the way\'s door open: the drawbridge\'s builders wait'
    end
    return nil
end

function over(d, t)
    if type(d) ~= 'table' or d.open_for ~= 'build' then return false end
    local since = tonumber(d.opened_tick)
    return since ~= nil and (tonumber(t) or 0) - since >= OPEN_MAX_TICKS
end

function paused_wait(d, t)
    local p = type(d) == 'table' and tonumber(d.build_paused) or nil
    if not p then return nil end
    local left = REOPEN_AFTER_TICKS - ((tonumber(t) or 0) - p)
    if left > 0 then
        return ('the gate was open %d days for the drawbridge\'s builders: shut %d more tick(s)')
            :format(OPEN_MAX_TICKS // 1200, left)
    end
    return nil
end

