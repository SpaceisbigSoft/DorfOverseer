-- ai-threats-cells: moon_cell: the werebeast's, the vampire's and the insane one's cells, worked through on each call.
--
-- (0.112) A part of ai-threats, not a script of its own: ai-threats.lua loads it into its own environment, right after
-- ai-threats-actions, so every name here is reqscript('ai-threats').name and the names defined there are in reach.

if not PART_LOCALS then qerror('ai-threats-cells is a part of ai-threats; run ai-threats') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-threats-cells'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local U, now_tick, name_of, save_state, changed, burrow_named, W, in_zone, zone_doors, other_in_zone, ready_were_room, cell_room, insane_held, confine, unconfine, move_in = PART_LOCALS.U, PART_LOCALS.now_tick, PART_LOCALS.name_of, PART_LOCALS.save_state, PART_LOCALS.changed, PART_LOCALS.burrow_named, PART_LOCALS.W, PART_LOCALS.in_zone, PART_LOCALS.zone_doors, PART_LOCALS.other_in_zone, PART_LOCALS.ready_were_room, PART_LOCALS.cell_room, PART_LOCALS.insane_held, PART_LOCALS.confine, PART_LOCALS.unconfine, PART_LOCALS.move_in   -- the locals of ai-threats-actions

-- Werebeasts in cells for the full moon: each id given gets a burrow on its
-- room (a jail, else a free bedroom); once the dwarf is inside, the room's
-- doors are locked. release: unlocked (only the doors the AI locked), the
-- dwarf out of the burrow, every cell not in `ids` let out too.
function moon_cell(ids, release, dry_run, txt, opts, raw)
    opts = type(opts) == 'table' and opts or {}
    -- (r33a) the bridge's action, for its dead_only and all (booleans, checked there)
    if type(raw) == 'table' then
        if raw.dead_only == true then opts.dead_only = true end
        if raw.all == true then opts.all = true end
    end
    local d = load_state()
    local t = now_tick()
    local want = {}
    for _, id in ipairs(ids or {}) do want[tostring(id)] = true end
    local out = {ok = true, placed = {}, locked = {}, released = {}, waiting = {}, dry_run = dry_run or nil}
    local function dead_or_gone(u) return (not u) or dfhack.units.isDead(u) end
    -- (0.105.114) a release waits while any living werebeast is in its beast
    -- form or a cursed one is fighting
    -- (r33a) dead_only: a release of the dead (or gone) werebeasts' cells only
    -- (B, 26 Nov: the two calls flipped a reserved cell every 20-40 s). A release
    -- keeps a living cursed dwarf's reserved cell unless `all` (the Rules
    -- switch off): nobody is in it, and the reserve would only take it again.
    local dead_only = release and opts.dead_only == true
    if release and not dry_run and not dead_only then
        for uid, c in pairs(d.cells) do
            local u = df.unit.find(tonumber(uid))
            if type(c) == 'table' and not dead_or_gone(u) then
                local okc, fight = pcall(function() return u.opponent.unit_id ~= -1 end)
                if changed(u) or (okc and fight) then
                    return {ok = false, rejected = true, wait = true,
                            error = name_of(u, txt) .. (changed(u) and ' is in its beast form' or ' is in a fight')
                                .. ': no werebeast let out yet'}
                end
            end
        end
    end
    for uid, c in pairs(d.cells) do      -- (0.106 weres) one in a vault is the watcher's alone
        if type(c) == 'table' and c.kind == 'vault' then want[uid] = nil end
    end
    local function free(uid, c)
        if c.kind == 'vault' then return end
        local u = df.unit.find(tonumber(uid))
        local living = u and not dead_or_gone(u)
        -- (r33a) a release of the dead's cells: a living dwarf's cell untouched (said
        -- as kept only when cursed: a cell for the living isn't this call's)
        if dead_only and living then
            return
        end
        if release and living and c.reserved and not c.locked and opts.all ~= true then
            out.kept = out.kept or {}
            table.insert(out.kept, name_of(u, txt) .. ' (reserved)')
            return
        end
        -- (0.105.0 review) never a cell whose werebeast has changed now (raging).
        -- (0.105.114) a dead one's cell is freed
        if u and changed(u) and not dfhack.units.isDead(u) then
            out.kept = out.kept or {}
            table.insert(out.kept, name_of(u, txt))
            return
        end
        -- (R37) a living one's drawbridge cell stays up the whole full-moon date (DF's
        -- moon_phase 27 to 0, the change's window); unread: as before
        local okp, ph = pcall(function() return df.global.world.world_data.moon_phase end)
        if living and c.kind == 'were' and okp and (ph == 27 or ph == 0) and not were_unworkable(c) then
            out.kept = out.kept or {}
            table.insert(out.kept, name_of(u, txt) .. ' (the full moon is up)')
            return
        end
        -- (0.105.114) a living cursed dwarf's cell is kept unless this is a
        -- release: a call that didn't name them (a list cut short) let them out
        if not release and u and not dead_or_gone(u) and type(were_cursed) == 'function' then
            local okw, cursed = pcall(were_cursed, u)
            if okw and cursed then
                out.kept = out.kept or {}
                table.insert(out.kept, name_of(u, txt))
                return
            end
        end
        -- (0.105.115 item24) a were cell: its bridge lowered first; not lowered
        -- (someone on the tile, the lever unlinked), the cell is kept as it is
        -- (r33a) a were cell whose bridge isn't there (or the cell gone): freed as a
        -- plain room (its doors unlocked, the record dropped), said in notes
        local gone = c.kind == 'were' and were_unworkable(c)
        if gone then
            out.notes = out.notes or {}
            table.insert(out.notes, ('the cell of %s was on record behind a drawbridge (%s): freed as a plain room')
                :format(u and name_of(u, txt) or ('unit ' .. tostring(uid)), gone))
        end
        if c.kind == 'were' and not gone then
            local okr, down, why = pcall(function()
                local wc = W().find(c.zone)
                if not wc then return true end
                return W().set_raised(wc, false, dry_run)
            end)
            -- (r33a) a dead one's cell whose bridge stands down already (its lever
            -- unlinked: set_raised refuses before it looks): nothing to lower
            if not (okr and down) and dead_or_gone(u) then
                local okd, isdown = pcall(function()
                    local st = W().cell_state(W().find(c.zone))
                    return not st.raised and not st.moving
                end)
                if okd and isdown then okr, down = true, true end
            end
            if not (okr and down) then
                out.errors = out.errors or {}
                table.insert(out.errors, 'the drawbridge of ' .. (u and name_of(u, txt) or ('unit ' .. tostring(uid))) .. '\'s cell stays up: '
                    .. tostring(okr and why or down):sub(1, 100))
                return
            end
        end
        local pre = {}
        for _, id in ipairs(type(c.pre) == 'table' and c.pre or {}) do pre[tostring(id)] = true end
        if not dry_run then
            -- (13c) a door left locked, or a burrow not cleared, is said (it was
            -- silently dropped with the cell's record)
            local function failed(what, err)
                out.errors = out.errors or {}
                table.insert(out.errors, what .. ': ' .. tostring(err):sub(1, 100))
            end
            for _, bid in ipairs(c.doors or {}) do
                local okd, err = pcall(function()
                    if pre[tostring(bid)] then return end     -- (0.105.114) locked before the cell: left so
                    local b = df.building.find(bid)
                    if b and not select(2, U.lock_door(b, false, 'cell')) then error('the lock could not be written') end -- (0.105.47) ai-util: the walk map redone
                end)
                if not okd then failed('door ' .. tostring(bid), err) end
            end
            local okb, err = pcall(function()
                local b = burrow_named(CELL_PREFIX .. uid, false)
                if b then
                    if u then dfhack.burrows.setAssignedUnit(b, u, false) end
                    dfhack.burrows.clearTiles(b)
                end
                if u and not dead_or_gone(u) then unconfine(u, c) end   -- (0.105.115 item18) their burrows back
            end)
            if not okb then failed('cell burrow ' .. tostring(uid), err) end
            d.cells[uid] = nil
        end
        if dead_or_gone(u) then
            out.dead = (out.dead or 0) + 1
        else
            table.insert(out.released, name_of(u, txt))
        end
    end
    for uid, c in pairs(d.cells) do
        if type(c) == 'table' and (release or not want[uid]) then free(uid, c) end
    end
    -- (fix148 X1) a release that let nobody out and freed no dead one's cell, only
    -- errors (a drawbridge that stays up) or cells kept: said as no_effect, so the
    -- brain backs off (D: re-asked every cycle for 395 min). Nothing more is let out
    -- here: the werebeasts stay in until the next call can free them
    if release and not dry_run and #out.released == 0 and (out.dead or 0) == 0 and (out.errors or out.kept) then
        out.no_effect = true
        out.note = 'nothing let out: ' .. tostring((out.errors or {})[1] or ((out.kept or {})[1] and ('kept: ' .. out.kept[1])) or '?'):sub(1, 120)
    end
    -- (r33a) a dead-only release with nothing dead left to free: as a nothing-to-do
    if dead_only and (out.dead or 0) == 0 and not out.errors then
        return {ok = false, rejected = true, nothing_to_do = true, error = 'no dead werebeast\'s cell on record'}
    end
    -- (0.105.115 item18) a cursed dwarf outside the cell moved in (said either way)
    local function try_move(u, z)
        if dry_run then
            out.would_move = out.would_move or {}
            table.insert(out.would_move, name_of(u, txt))
            return
        end
        local moved, why = move_in(u, z, u.id)
        if moved then
            out.moved = out.moved or {}
            table.insert(out.moved, name_of(u, txt))
        else
            -- (0.105.136) who stands in it, said (A, 28 Nov: "someone else" 8 times, never who)
            local who = ''
            if why == 'someone else in the cell' then
                local okw, names = pcall(cell_others, {zone = z.id}, u.id, txt)
                if okw and type(names) == 'table' and #names > 0 then who = ' (' .. table.concat(names, ', ') .. ')' end
            end
            out.not_moved = out.not_moved or {}
            table.insert(out.not_moved, name_of(u, txt) .. ': ' .. tostring(why) .. who)
        end
        return why
    end
    if not release then
        local taken = {}
        for _, c in pairs(d.cells) do if type(c) == 'table' and c.zone then taken[c.zone] = true end end
        -- the cell's burrow on room z, the dwarf its only member: the new record, or nil and why
        -- (0.105.0 review) made inside pcall: a failure is said, and the cells already done
        -- this call are still saved below
        local function make_cell(u, uid, z, kind)
            local okb, eb = pcall(function()
                local b = burrow_named(CELL_PREFIX .. uid, true)
                dfhack.burrows.clearTiles(b)
                for y = z.y1, z.y2 do
                    for x = z.x1, z.x2 do
                        if in_zone(z, x, y, z.z) then dfhack.burrows.setAssignedTile(b, xyz2pos(x, y, z.z), true) end
                    end
                end
                dfhack.burrows.setAssignedUnit(b, u, true)
            end)
            if not okb then return nil, eb end
            local c = {zone = z.id, kind = kind, tick = t, doors = {}, fallback = cell_fallback({kind = kind}) or nil}
            d.cells[uid] = c
            taken[z.id] = true
            local n = confine(u, c)
            if n > 0 then out.unburrowed = (out.unburrowed or 0) + n end
            return c
        end
        -- (0.105.136) A, 28 Nov: another dwarf in the cell, the move refused 8 times. Refused
        -- for that with the change close (move_in) or CELL_SWAP_AFTER times: another free
        -- room. None: the next call tries again. Returns the cell (z, c) to go on with.
        local function move_or_swap(u, uid, z, c)
            local why = try_move(u, z)
            if why ~= 'someone else in the cell' or dry_run or not c or c.locked then return z, c end
            c.crowded = (tonumber(c.crowded) or 0) + 1
            if not opts.move_in and c.crowded < CELL_SWAP_AFTER then return z, c end
            local skip = {}
            for k, v in pairs(taken) do skip[k] = v end
            skip[z.id] = true
            local z2, kind2 = cell_room(u.pos, skip, u.id, d)
            for _ = 1, 8 do                    -- a room nobody stands in (a jail or bedroom may hold one)
                if not z2 or not other_in_zone(z2, u.id) then break end
                skip[z2.id] = true
                z2, kind2 = cell_room(u.pos, skip, u.id, d)
            end
            if not z2 or other_in_zone(z2, u.id) then return z, c end
            local left = c.burrows_left
            local c2 = make_cell(u, uid, z2, kind2)
            if not c2 then return z, c end
            if type(left) == 'table' then
                c2.burrows_left = c2.burrows_left or {}
                for _, bid in ipairs(left) do table.insert(c2.burrows_left, bid) end
            end
            out.swapped = out.swapped or {}
            table.insert(out.swapped, ('%s: another dwarf in the cell, another room taken (%s)'):format(
                name_of(u, txt), tostring(kind2)))
            try_move(u, z2)
            return z2, c2
        end
        -- (0.105.119 item31) the side cells being dug: their door placed once dug, ready once built
        for key, rec in pairs(d.digs) do
            if type(rec) == 'table' and rec.door and not rec.ready then
                local okst, st = pcall(W().side_step, rec, dry_run, t)
                if okst and st == 'ready' and not dry_run then rec.ready = true end
                out.side = out.side or {}
                table.insert(out.side, key .. ': ' .. tostring(okst and st or 'unreadable'))
            end
            if type(rec) == 'table' and not rec.ready then taken[key] = true end
        end
        for uid in pairs(want) do
            local u = df.unit.find(tonumber(uid))
            -- (0.105.96) a soldier out of the squad first: a squad's orders take them
            -- past the cell's burrow (B, 23 Nov: two changed outside their cells)
            local oksq, in_squad = pcall(function() return u.military.squad_id ~= -1 end)
            if u and not opts.reserve and not dfhack.units.isDead(u) and not changed(u) and oksq and in_squad then
                local name = name_of(u, txt)
                if dry_run then
                    out.unsquad = out.unsquad or {}
                    table.insert(out.unsquad, name)
                else
                    local oks, done = pcall(function() return dfhack.military.removeFromSquad(u.id) end)
                    out.unsquad = out.unsquad or {}
                    table.insert(out.unsquad, name .. ((oks and done) and '' or ' (the game kept them in the squad)'))
                end
            end
            if u and not dfhack.units.isDead(u) then
                local c = d.cells[uid]
                -- (0.105.103) on record as locked, its doors not held in the game: lock again
                -- (0.105.114) its doors kept on record (they were wiped, and a door
                -- still locked was then left off it: E's cells read "doors 0",
                -- never held, and were relocked every cycle)
                if c and c.locked and not cell_doors_held(c) then
                    out.relock = out.relock or {}
                    table.insert(out.relock, name_of(u, txt))
                    if not dry_run then c.locked = nil end
                end
                -- (0.105.119 item34/31) locked in, yet not inside (F, 25 Nov: Besmar):
                -- not locked, moved in again now
                if c and c.locked and not c.reserved and cell_has(c, u) == false then
                    out.escaped = out.escaped or {}
                    table.insert(out.escaped, ('%s (at %d,%d,%d)'):format(name_of(u, txt), u.pos.x, u.pos.y, u.pos.z))
                    if not dry_run then c.locked = nil end
                    opts.move_in = true
                end
                -- (item31) a were cell taken while its lever was unlinked: a were cell once linked
                if c and c.kind == 'were_open' then
                    pcall(function()
                        local wc = W().find(c.zone)
                        local st = wc and W().cell_state(wc)
                        if st and st.built and st.linked and not dry_run then c.kind = 'were' end
                    end)
                end
                -- (r33a) a were cell whose drawbridge isn't there (never built, gone):
                -- nothing holds them in it. Not locked (or its record says locked and
                -- nothing holds it): the record dropped, another room taken (a jail,
                -- a bedroom, a room with a door, else one dug); said
                if c and c.kind == 'were' and not (c.locked and cell_doors_held(c)) then
                    local why = were_unworkable(c)
                    if why then
                        out.rekind = out.rekind or {}
                        table.insert(out.rekind, name_of(u, txt) .. ': ' .. why .. ': another room')
                        if not dry_run then d.cells[uid] = nil end
                        if c.zone then taken[c.zone] = true end      -- not this one again this call
                        c = nil
                    end
                end
                -- (R37) in a door room (a fallback: the beast breaks doors) and a drawbridge
                -- cell ready now: moved to it before the change (never in beast form or a fight)
                local okf, fight = pcall(function() return u.opponent.unit_id ~= -1 end)
                if c and cell_fallback(c) and not changed(u) and not (okf and fight) then
                    local skip = {}
                    for k, v in pairs(taken) do skip[k] = v end
                    local zw = ready_were_room(u.pos, skip, u.id)
                    if zw then
                        out.to_bridge = out.to_bridge or {}
                        table.insert(out.to_bridge, name_of(u, txt) .. ': from a ' .. tostring(c.kind) .. ' (a door) to a cell behind a drawbridge')
                        if c.reserved and not dry_run then
                            taken[c.zone] = nil
                            c.zone, c.kind, c.fallback, c.door_broken = zw.id, 'were', nil, nil
                            taken[zw.id] = true
                        elseif not dry_run then
                            unlock_cell(c)
                            taken[c.zone] = nil
                            local was_in, left = c.locked or cell_has(c, u), c.burrows_left
                            local c2 = make_cell(u, uid, zw, 'were')
                            if c2 then
                                for _, bid in ipairs(type(left) == 'table' and left or {}) do table.insert(c2.burrows_left, bid) end
                                if was_in then c2.tick = t - CELL_MOVE_TICKS end     -- moved over now
                                c = c2
                            else
                                d.cells[uid] = nil
                                c = nil
                            end
                        end
                    end
                end
                local z = c and c.zone and zone_by_id(c.zone)
                -- (item31) a cell made ready before the moon (reserved): still free for them?
                if c and c.reserved and not opts.reserve then
                    local okz, other = pcall(function()
                        return c.kind ~= 'were' and c.kind ~= 'were_open' and z and z.assigned_unit_id ~= -1
                            and z.assigned_unit_id ~= u.id and c.kind == 'bedroom'
                    end)
                    if not z or (okz and other) or other_in_zone(z, u.id) and not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then
                        if not dry_run then d.cells[uid] = nil end
                        taken[c.zone] = nil
                        c, z = nil, nil
                    end
                end
                if opts.reserve and c then
                    -- (item31) a reserve call touches no cell already made
                elseif not z or (c and c.reserved and not opts.reserve) then
                    local kind = c and c.kind
                    if not z then z, kind = cell_room(u.pos, taken, u.id, d) end
                    if not z then
                        -- (0.105.119 item31) no room at all: a side cell dug off the nearest
                        -- corridor (A, 25 Nov: 39 calls refused, 25 dead), never a refusal
                        local okw, site = pcall(function() return W().side_site(u.pos, taken) end)
                        site = okw and site or nil
                        out.digging = out.digging or {}
                        if site then
                            local key = W().side_key(site)
                            local okd, n = pcall(function() return W().side_dig(site, dry_run) end)
                            n = okd and tonumber(n) or 0
                            if not dry_run then
                                site.tick, site.dug, site.for_uid = t, t, tonumber(uid)
                                d.digs[key] = site
                            end
                            taken[key] = true
                            table.insert(out.digging, ('%s: a side cell at %d,%d,%d (%d tiles designated)'):format(
                                name_of(u, txt), site.x, site.y, site.z, n))
                        else
                            out.error = 'no jail, bedroom, office, tomb or were cell for a cell, and no rock beside a corridor near '
                                .. name_of(u, txt) .. ' to dig one in'
                            out.ok = #out.placed + #out.locked > 0
                        end
                    elseif opts.reserve then
                        if not dry_run then
                            d.cells[uid] = {zone = z.id, kind = kind, tick = t, doors = {}, reserved = true,
                                            fallback = cell_fallback({kind = kind}) or nil}   -- (R37)
                        end
                        taken[z.id] = true
                        out.reserved = out.reserved or {}
                        table.insert(out.reserved, name_of(u, txt) .. ' (' .. tostring(kind) .. ')')
                        z = nil
                    elseif not dry_run then
                        local c2, eb = make_cell(u, uid, z, kind)
                        if c2 then
                            c = c2
                        else
                            out.error = 'the cell\'s burrow could not be made: ' .. tostring(eb)
                            out.ok = #out.placed + #out.locked > 0
                            z = nil
                        end
                    end
                    if z then table.insert(out.placed, name_of(u, txt)) end
                    -- (0.105.115 item18) the change close: the new cell's dwarf moved in at once
                    -- (locked by the next call, once they are seen inside and alone)
                    if z and c and opts.move_in and not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then z, c = move_or_swap(u, uid, z, c) end
                elseif not c.locked then
                    -- (0.105.115 item18) outside their cell: out of every other burrow
                    -- (one given since), and moved in once they've waited CELL_MOVE_TICKS
                    -- or the brain says the change is close
                    if not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then
                        if not dry_run then
                            local n = confine(u, c)
                            if n > 0 then out.unburrowed = (out.unburrowed or 0) + n end
                        end
                        if t - (tonumber(c.tick) or t) >= CELL_MOVE_TICKS or opts.move_in then z, c = move_or_swap(u, uid, z, c) end
                    end
                    if in_zone(z, u.pos.x, u.pos.y, u.pos.z) and other_in_zone(z, u.id) then
                        table.insert(out.waiting, name_of(u, txt))       -- (0.105.0 review) someone else inside
                    elseif in_zone(z, u.pos.x, u.pos.y, u.pos.z) and c.kind == 'were' then
                        -- (0.105.115 item24) alone inside a were cell: its bridge raised (a wall)
                        local okr, up, why = pcall(function()
                            local wc = W().find(c.zone)
                            if not wc then return false, 'the cell is gone' end
                            return W().set_raised(wc, true, dry_run)
                        end)
                        -- (R30b) raised, yet DF's walk map still joins the cell to the corridor:
                        -- not locked (said; the next call looks again)
                        local okj, open = false, nil
                        -- (R32 a) still rising (DF moves it over the next ticks): not a wall yet,
                        -- the walk map not yet cut; neither locked nor "not sealed" (the next call looks)
                        local rising = okr and up and why == 'raising'
                        if rising then
                            table.insert(out.waiting, name_of(u, txt))
                            out.raising = out.raising or {}
                            table.insert(out.raising, name_of(u, txt))
                        elseif okr and up and not dry_run then
                            okj, open = pcall(function()
                                local wc = W().find(c.zone)
                                return wc and W().joined(wc)
                            end)
                        end
                        if rising then
                            -- said above
                        elseif okr and up and okj and open == true then
                            table.insert(out.waiting, name_of(u, txt))
                            out.not_sealed = out.not_sealed or {}
                            table.insert(out.not_sealed, name_of(u, txt) .. ': the bridge is up, yet DF walks out of the cell')
                        elseif okr and up then
                            if not dry_run then c.locked = true end
                            table.insert(out.locked, name_of(u, txt))
                        else
                            table.insert(out.waiting, name_of(u, txt))
                            out.not_raised = out.not_raised or {}
                            table.insert(out.not_raised, name_of(u, txt) .. ': ' .. tostring(okr and why or up):sub(1, 100))
                        end
                    elseif in_zone(z, u.pos.x, u.pos.y, u.pos.z) and c.kind == 'were_open' then
                        -- (item31) inside a were cell whose lever isn't linked yet: held by the burrow
                        -- alone, the bridge raised once the lever is linked
                        table.insert(out.waiting, name_of(u, txt))
                        out.open_cell = out.open_cell or {}
                        table.insert(out.open_cell, name_of(u, txt))
                    elseif in_zone(z, u.pos.x, u.pos.y, u.pos.z) then
                        local insane = insane_held()
                        c.doors = type(c.doors) == 'table' and c.doors or {}
                        -- (R37) a door on record gone from the game (the beast broke it): off the record
                        local standing = {}
                        for _, id in ipairs(c.doors) do
                            local okb, b = pcall(df.building.find, tonumber(id) or id)
                            if not okb or b ~= nil then table.insert(standing, id) end
                        end
                        if not dry_run then c.doors = standing end
                        local mine, would = {}, 0
                        for _, id in ipairs(c.doors) do mine[tostring(id)] = true end
                        for id, b in pairs(zone_doors(z)) do
                            local okf, f = pcall(function() return b.door_flags.forbidden end)
                            if okf then would = would + 1 end
                            if okf and not f then
                                if not dry_run then
                                    U.lock_door(b, true, 'cell') -- (0.105.47) ai-util: the walk map redone
                                    if not mine[tostring(id)] then table.insert(c.doors, id) end
                                end
                            elseif okf and not dry_run and not mine[tostring(id)] then
                                -- (0.105.40b fix) locked by ai-insane already: the cell's now
                                -- (ai-insane drops it without opening it). (0.105.114) any door
                                -- locked already goes on the record too (held is checked by
                                -- it), but one not ai-insane's is left locked at the release
                                table.insert(c.doors, id)
                                if not insane[id] then
                                    c.pre = type(c.pre) == 'table' and c.pre or {}
                                    table.insert(c.pre, id)
                                end
                            end
                        end
                        -- (R37) locked only when a door really holds (F, 5 Dec: "locked" with
                        -- the door broken, read not held, "relock" every cycle): none left, said
                        local held = dry_run and would or 0
                        if not dry_run then
                            for _, id in ipairs(c.doors) do
                                local okh, h = pcall(function() return df.building.find(tonumber(id) or id).door_flags.forbidden end)
                                if not okh or h then held = held + 1 end
                            end
                            c.locked, c.door_broken = held > 0 or nil, held == 0 or nil
                        end
                        if held > 0 then
                            table.insert(out.locked, name_of(u, txt))
                        else
                            out.door_broken = out.door_broken or {}
                            table.insert(out.door_broken, name_of(u, txt) .. ': no door left on the ' .. tostring(c.kind)
                                .. ' (broken, or none): not locked, held by its burrow alone')
                        end
                    else
                        table.insert(out.waiting, name_of(u, txt))
                    end
                end
            end
        end
    end
    if not dry_run then
        save_state(d)
        hold_cell_doors(d)       -- (0.105.115 item18) the locked cells' doors: no other rule unlocks them
    end
    if #out.placed + #out.locked + #out.released + #out.waiting + #(out.unsquad or {}) + #(out.relock or {}) + (out.dead or 0) + #(out.moved or {})
            + #(out.reserved or {}) + #(out.digging or {}) + #(out.escaped or {}) + #(out.side or {}) + #(out.rekind or {}) + #(out.swapped or {}) + #(out.door_broken or {}) + #(out.to_bridge or {}) == 0 and not out.error and not out.errors then   -- (item31)   -- (0.105.96, verifier) a squad left counts
        return {ok = false, rejected = true, nothing_to_do = true, error = 'every cell is as it should be'}
    end
    return out
end
