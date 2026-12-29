-- (0.105.151 item18) What a killer in the death log was: the bridge's
-- death_details asks here for killer_kind and killer_visitor.
--
-- Why: a Cyclops and a Giantess (semi-megabeasts) and a wild Weregiraffe
-- that "has come!" (a night creature) were told as 'outsider' killers, since
-- dfhack.units.isGreatDanger covers neither; and killer_visitor was true on
-- every killer, a forgotten beast too: dfhack.units.isVisitor counts DF's
-- uninvited flag (flags2.visitor_uninvited), which every wild arrival has.
-- The brain read such kills as "a visitor's killing" (a heist lockout, the
-- library shut) and ai-threats marked the beast "turned".
--
--   kind(k)       'ghost', 'great beast' (great danger, forgotten beast,
--                 megabeast, semi-megabeast, titan, demon), 'were' or
--                 'night creature', 'citizen', 'animal', 'outsider'
--   is_guest(k)   a real guest: DF's visitor flag (flags2.visitor) without
--                 the uninvited one; an outsider (or one of the fort's civ),
--                 never a beast, night creature, animal or ghost
--   tantrum_ok(kind)  may a killer of this kind be in a tantrum, berserk or
--                 possessed (not an animal, beast, night creature or ghost)
--
-- Every read behind pcall: a fake game (old tests) or another DF fails open.
--@module = true

local function is(f, u)
    if type(f) ~= 'function' then return false end
    local ok, v = pcall(f, u)
    return ok and v == true
end

local function units() return (dfhack and dfhack.units) or {} end

-- the killer's caste raw and creature raw, or nil
local function raws(k)
    local ok, cr, ca = pcall(function()
        local c = df.global.world.raws.creatures.all[k.race]
        return c, c and c.caste[k.caste]
    end)
    if ok then return cr, ca end
    return nil, nil
end

local function caste_flag(k, name)
    local _, ca = raws(k)
    if not ca then return false end
    local ok, v = pcall(function() return ca.flags[name] end)
    return ok and v == true
end

-- the creature's name ('weregiraffe', 'cyclops'), lower case, or ''
function creature_name(k)
    local cr = raws(k)
    local ok, n = pcall(function() return cr.name[0] end)
    if ok and type(n) == 'string' then return n:lower() end
    return ''
end

function is_beast(k)
    local U = units()
    return is(U.isGreatDanger, k) or is(U.isForgottenBeast, k) or is(U.isMegabeast, k)
        or is(U.isSemiMegabeast, k) or is(U.isTitan, k) or is(U.isDemon, k)
        or caste_flag(k, 'MEGABEAST') or caste_flag(k, 'SEMIMEGABEAST')
end

function is_night(k)
    return is(units().isNightCreature, k) or caste_flag(k, 'NIGHT_CREATURE')
end

function is_were(k)
    if creature_name(k):find('^were') then return true end
    local ok, w = pcall(function()
        local r = k.enemy.normal_race
        return r ~= nil and r ~= -1 and r ~= k.race
    end)
    return ok and w == true
end

function kind(k)
    local U = units()
    if is(U.isGhost, k) then return 'ghost' end
    if is_beast(k) then return 'great beast' end
    local citizen = is(U.isCitizen, k) or is(U.isOwnCiv, k)
    -- a citizen were (in beast form) is still told as a citizen, as before
    if not citizen and is_night(k) then return is_were(k) and 'were' or 'night creature' end
    if citizen then return 'citizen' end
    if is(U.isAnimal, k) then return 'animal' end
    return 'outsider'
end

function is_guest(k, kind_)
    kind_ = kind_ or kind(k)
    if kind_ ~= 'outsider' and kind_ ~= 'citizen' then return false end
    local ok, v = pcall(function()
        return k.flags2.visitor == true and not k.flags2.visitor_uninvited
    end)
    return ok and v == true
end

local NO_TANTRUM = {animal = true, ['great beast'] = true, ['night creature'] = true, were = true, ghost = true}
function tantrum_ok(kind_)
    return not NO_TANTRUM[kind_]
end

-- (0.119 n5) The men of two raids (10 and 6) bled to death on the way home, a titan about that hurls fire: no killer named.
-- Into the death's event: does he burn, and the great danger nearest him
function bled_near(ev, u, txt)
    pcall(function() ev.burning = reqscript('ai-hazards').unit_heat(u).on_fire or nil end)
    for _, b in ipairs((df.global.world.units or {}).active or {}) do
        pcall(function()
            if not dfhack.units.isGreatDanger(b) or dfhack.units.isDead(b) or b.flags1.caged then return end
            local d = math.max(math.abs(b.pos.x - u.pos.x), math.abs(b.pos.y - u.pos.y), math.abs(b.pos.z - u.pos.z))
            if not ev.beast_off or d < ev.beast_off then ev.beast_off, ev.beast = d, txt(dfhack.units.getReadableName(b)) end
        end)
    end
end
