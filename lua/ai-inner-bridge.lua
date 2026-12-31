--@ module = true
-- Plans and builds inner bridges. Overseer callers may use ask, step, state, at, raise, lower, cancel, and boxes.
VERSION_MARK = '0.110.0'

local function GM() return reqscript('ai-inner-game') end
local function IW() return reqscript('ai-inner-watch') end
local function P() return reqscript('ai-inner-plan') end
local function D() return reqscript('ai-defence-works') end
local function try(fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    return nil, a
end

local DAY, RETRY = 1200, 84 * 1200
local SEARCH, DRY_SEARCH

local function bad(why) return {ok = false, error = why} end
local function rejected(why) return {ok = false, rejected = true, error = why} end
local function refused(why) return {ok = false, rejected = true, refused = true, error = why} end
local function wait(why, stage, missing)
    return {ok = false, waiting = true, rejected = true, error = why, stage = stage, mechanisms = missing}
end
local function stage_ok(stage, dry) return {ok = true, stage = stage, dry_run = dry and true or nil} end
local function same(p, x, y, z) return p.x == x and p.y == y and p.z == z end
local function point(p) return {x = p.x, y = p.y, z = p.z} end
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
local function find(d, id)
    for i, w in ipairs(d.list) do if w.id == id then return w, i end end
end
local function retry_left(no, now)
    if not no or now < no.tick then return 0 end
    return math.max(0, RETRY * math.min(4, no.n or 1) - (now - no.tick))
end
local function record_no(d, who, why, site)
    local old = d.no[who]
    d.no[who] = {at = site and key(site) or nil, why = why, tick = GM().GAME.tick(), n = (old and old.n or 0) + 1}
end

local function reserve(d)
    local ends = {}
    for _, w in ipairs(d.list) do
        for _, p in ipairs(P().span(w.site).ends) do ends[#ends + 1] = p end
    end
    GM().GAME.keep_off(#ends > 0 and ends or nil)
end

function keep_ground()
    local d, err = GM().load()
    if not d then return bad(err) end
    reserve(d)
end

local function decks_overlap(a, b)
    return a.tiles[1].z == b.tiles[1].z
        and a.x < b.x + b.w and b.x < a.x + a.w
        and a.y < b.y + b.h and b.y < a.y + a.h
end

local function footprint_claim(d, s)
    local plan = P()
    local deck = plan.span(s)
    if not deck then return nil, 'no sound bridge site' end
    local overlap
    for _, w in ipairs(d.list) do
        if not w.given_up and w.site.z == s.z then
            -- Same-center retries keep their existing ID, including in older saves.
            if same(w.site, s.x, s.y, s.z) then return w end
            if not overlap then
                local other = plan.span(w.site)
                overlap = other and decks_overlap(deck, other)
            end
        end
    end
    if overlap then return nil, 'another bridge owns part of this span' end
end

local function claim_at(d, s, who, set)
    local existing, why = footprint_claim(d, s)
    if existing and (existing.who ~= who or existing.set ~= set) then return nil, 'another bridge owns this site' end
    return existing, why
end

local function add(d, req, who, set, dry)
    local s = P().clean_site(req)
    if not s then return rejected('no sound bridge site') end
    if req.u ~= nil then s.u = req.u end
    local existing, why = claim_at(d, s, who, set)
    if why then return rejected(why) end
    if existing then
        if not dry then reserve(d) end
        return {ok = true, id = existing.id, had = true, dry_run = dry and true or nil}
    end
    local id = d.next
    if not dry then
        d.next = id + 1
        d.list[#d.list + 1] = {id = id, site = s, who = who, set = set, since = GM().GAME.tick(),
            tries = {}, skip = {}, link_jobs = 0, recent = {}, moves = 0, downs = 0, seen_breach = {}}
        GM().save(d)
        reserve(d)
    end
    return {ok = true, id = id, dry_run = dry and true or nil}
end

function ask(req, dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    if type(req) ~= 'table' or type(req.who) ~= 'string' or not req.who:match('^%S+$') then
        return rejected('who is asking for the bridge?')
    end
    if req.set ~= nil and (type(req.set) ~= 'string' or req.set == '') then return rejected('invalid bridge set') end
    if req.u ~= nil and (type(req.u) ~= 'number' or req.u % 1 ~= 0) then return rejected('invalid run position') end
    local s, no = P().clean_site(req), d.no[req.who]
    if s and no and no.at == key(s) and retry_left(no, GM().GAME.tick()) > 0 then return refused(no.why) end
    return add(d, req, req.who, req.set, dry)
end

function cancel(id, dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local w, i = find(d, id)
    if not w then return bad('no such bridge') end
    local p = GM().pieces(w)
    if p.br or p.lv then return bad('it stands') end
    if not dry then
        table.remove(d.list, i)
        GM().save(d)
        reserve(d)
    end
    return {ok = true, id = id, dry_run = dry and true or nil}
end

local function context(game) return {flood = game.flood, count = game.count} end
local function reason(s, why)
    why = why or 'no place for a bridge'
    s.reasons[why] = (s.reasons[why] or 0) + 1
end

local function set_of(site) return ('hall:%s:%s'):format(site.floor, site.run) end
local function link_owner(link) return ('link:%s:%s'):format(link.site.floor, link.id) end
local function set_conflict(d, site, links, set)
    local existing, why = claim_at(d, site, 'neck', set)
    if why then return why end
    local plan = P()
    local centers = {[key(site)] = true}
    local decks = {plan.span(existing and existing.site or site)}
    for _, l in ipairs(links) do
        local at = key(l.site)
        if centers[at] then return 'two bridges in the hall set need the same site' end
        centers[at] = true
        local claimed, conflict = claim_at(d, l.site, link_owner(l), set)
        if conflict then return conflict end
        local deck = plan.span(claimed and claimed.site or l.site)
        for _, other in ipairs(decks) do
            if decks_overlap(deck, other) then return 'two bridges in the hall set need the same deck tile' end
        end
        decks[#decks + 1] = deck
    end
end

local function hall_ties(site)
    for _, floor in ipairs(GM().GAME.floors()) do
        if floor.id == site.floor then return P().hall_links(floor, site.run) end
    end
    return {}
end

function search(floors_only_dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local game, plan, dry = GM().GAME, P(), not not floors_only_dry
    local now, no = game.tick(), d.no.neck
    if retry_left(no, now) > 0 then
        if dry then DRY_SEARCH = nil else SEARCH = nil end
        return refused(no.why)
    end
    local s = dry and DRY_SEARCH or not dry and SEARCH
    if not s then
        s = {list = {}, options = {}, i = 1, at = now, reasons = {}}
        local runs = {}
        for _, site in ipairs(plan.spots(game.floors())) do
            local run = site.run ~= nil and (tostring(site.floor) .. ':' .. tostring(site.run))
            if not runs[run] then
                local _, conflict = footprint_claim(d, site)
                local why = conflict or plan.fault(game.read, site)
                if why then reason(s, why)
                else
                    s.list[#s.list + 1] = site
                    if run then runs[run] = true end
                    if #s.list == 24 then break end
                end
            end
        end
        if dry then DRY_SEARCH = s else SEARCH = s end
    end
    local site = s.list[s.i]
    if site then
        -- (a hall with links that want a bridge closes with them alone: one set)
        local links, j = {}, plan.judge(context(game), site, {})
        if j.closes == false then
            local ties, others, bad_link = hall_ties(site), {}, nil
            for _, l in ipairs(ties or {}) do
                bad_link = bad_link or plan.fault(game.read, l.site)
                others[#others + 1] = l.site
            end
            if not ties or bad_link then j = {why = 'a link of the hall has no place for a bridge' .. (bad_link and ': ' .. bad_link or '')}
            elseif #others > 0 then links, j = ties, plan.judge(context(game), site, others) end
        end
        if j.closes == true and not j.parted then
            local set = #links > 0 and set_of(site) or nil
            local conflict = set_conflict(d, site, links, set)
            local score = j.score or 0
            if conflict then
                reason(s, conflict)
            else
                s.options[#s.options + 1] = {site = site, home = j.home, score = score, links = links, set = set}
            end
        else
            reason(s, j.why)
        end
        s.i = s.i + 1
    end
    local left = #s.list - s.i + 1
    if left > 0 then
        return {ok = true, searching = true, stage = 'search', left = left, dry_run = dry or nil}
    end
    if dry then DRY_SEARCH = nil else SEARCH = nil end
    local best, late_conflict
    for _, option in ipairs(s.options) do
        -- A mine can book ground between the search slices.
        local conflict = set_conflict(d, option.site, option.links, option.set)
        if conflict then
            late_conflict = late_conflict or conflict
        elseif not best or option.score > best.score then
            best = option
        end
    end
    if best then
        best.site.home = best.home
        local r = add(d, best.site, 'neck', best.set, dry)
        for _, l in ipairs(r.ok and best.links or {}) do add(d, l.site, link_owner(l), best.set, dry) end
        if r.ok then r.stage = 'site' end
        return r
    end
    if late_conflict then return rejected(late_conflict) end
    local why, most = 'no place for a bridge', 0
    for text, n in pairs(s.reasons) do
        if n > most or (n == most and text < why) then why, most = text, n end
    end
    if not dry then record_no(d, 'neck', why); GM().save(d) end
    return refused(why)
end

-- A link alone closes nothing: the hall's own way stays. It is asked for where a bridge stands (or is asked for) at the neck of a
-- hall it joins and the watch has found a way round it (w.round), and is of that bridge's set from then on: the two are judged, and rise, together.
local function pending_links(d, first)
    local plan = P()
    local have, n, now = {}, 0, GM().GAME.tick()
    for _, w in ipairs(d.list) do have[w.who], have[key(w.site)] = true, true end
    for _, neck in ipairs(d.list) do
        if neck.who == 'neck' and neck.round and not neck.given_up and neck.site.floor and neck.site.run then
            for _, l in ipairs(hall_ties(neck.site) or {}) do
                local who = link_owner(l)
                if not have[who] and not have[key(l.site)] and retry_left(d.no[who], now) == 0 then
                    local _, conflict = claim_at(d, l.site, who, neck.set or set_of(neck.site))
                    if not conflict then
                        if first then return l.site, who, neck end
                        n = n + 1
                    end
                end
            end
        end
    end
    if not first then return n end
end

function ask_links(dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local site, who, neck = pending_links(d, true)
    if site then
        if not dry then neck.set = neck.set or set_of(neck.site) end
        return add(d, site, who, neck.set or set_of(neck.site), dry)
    end
    return {ok = false, nothing_to_do = true}
end

local function build_one(d, w, c, gates, dry)
    local game, why = GM().GAME
    local lever = c.n == 'lever'
    if lever then
        local free = game.mechanisms()
        if not free then return wait('the mechanisms can\'t be counted', 'build') end
        if free < 3 + gates then
            return wait(('its lever and link take 3 mechanisms, %d free'):format(free), 'build', 3 + gates - free)
        end
        local p = w.lever
        if not p then
            local sides, sites, stairs = GM().sides(d, w), {}, game.stairs()
            for _, other in ipairs(d.list) do sites[#sites + 1] = other.site end
            if sides and sides.home then
                p = game.lever_spot(w, sides, function(pos) return P().lever_ok(game.read, pos, sites, stairs) end)
            end
        end
        if p then c.x, c.y, c.z = p.x, p.y, p.z
        else why = 'no free floor for its lever where the dwarves are' end
    end
    if dry then
        if why then return wait(why, 'build') end
        return stage_ok('build', true)
    end
    local built, said
    if not why then built, said = try(game.build, c, false) end
    w.tries = w.tries or {}
    if built then
        if lever then w.lever = point(c) end
        w.tries[c.n] = nil
        GM().save(d)
        game.placed(c)
        return {ok = true, stage = 'build', placed = 1, what = c.n}
    end
    if lever then w.lever = nil end
    why = why or ('the game would not place the %s%s'):format(c.n, said and (' (' .. tostring(said) .. ')') or '')
    w.tries[c.n] = (w.tries[c.n] or 0) + 1
    if w.tries[c.n] >= 4 then w.given_up = why end
    GM().save(d)
    return {ok = false, stage = 'build', error = why}
end

local function open_neck(d, w, dry)
    local game, result = GM().GAME
    local neck = game.neck(w)
    if not neck then result = 'not found'
    elseif game.project_open(w.site.pid, w.site.z) then return wait('its project is still open', 'neck')
    else
        local cells, designated = {}, false
        for _, p in ipairs(neck.sides) do
            local t = game.read(p.x, p.y, p.z)
            if not t then return wait('its neck tiles cannot be read', 'neck') end
            if t.shape == 'WALL' and (t.designated or game.job(p)) then designated = true
            elseif t.shape == 'WALL' then
                local why, err = try(function()
                    local rock = reqscript('ai-defence-plans').rock_fault
                    local fault = game.forbid(p.x, p.y, p.z) or rock(t, game.read(p.x, p.y, p.z + 1) or false)
                    -- what lies behind it stays whole: water, a room or a cavern there would be opened
                    local ox, oy = p.x - neck.door.x, p.y - neck.door.y
                    local dx, dy = w.site.dx, w.site.dy
                    for k = 0, 1 do fault = fault or rock(game.read(p.x + ox + k * dx, p.y + oy + k * dy, p.z)) end
                    local corner = game.read(p.x + ox - dx, p.y + oy - dy, p.z)         -- (the landing's: open is no matter, wet is)
                    return fault or (not corner or corner.liquid or corner.magma) and 'water beside it' or nil
                end)
                if err then return wait('its neck rock cannot be checked', 'neck') end
                if why then result = tostring(why); break end
                cells[#cells + 1] = {x = p.x, y = p.y, z = p.z, k = 'd'}
            end
        end
        if not result then
            if designated then
                if not dry and w.neck_at ~= neck.at then w.neck_at = neck.at; GM().save(d) end
                return wait('being dug', 'neck')
            end
            if #cells > 0 then
                if not dry then w.neck_at = neck.at; GM().save(d) end
                if dry or game.dig(cells) then return stage_ok('neck', dry) end
                return wait('the game would not take the dig', 'neck')
            end
            if game.door_at(neck.door) then
                if dry then return stage_ok('neck', true) end
                -- Leave taking the door to step if no other bridge advances.
                return wait('its door is being taken down', 'neck'), neck.door
            end
            if not dry then game.neck_open(w) end
            result = true
        end
    end
    if not dry then w.neck_done = result; GM().save(d) end
    return stage_ok('neck', dry)
end

local function next_work(w, p)
    local known = p.works and w.linked_seen or nil
    local view = {lever = w.lever, skip = w.skip, linked_seen = known}
    local j, err = try(D().todo, view, GM().layout(w))
    return j, view.linked_seen, err
end

local function advance(d, w, i, parts, gates, dry)
    local game, plan = GM().GAME, P()
    if not parts.br and not parts.lv and not w.judged then
        local why = plan.fault(game.read, w.site)
        if not why then
            local others = {}
            for _, other in ipairs(GM().members(d, w)) do
                if other.id ~= w.id then others[#others + 1] = other.site end
            end
            local j = plan.judge(context(game), w.site, others)
            if j.closes == nil then return wait(j.why or 'its sides cannot be judged yet', 'site') end
            if w.who == 'mine' and (j.home ~= 'near' or j.ways ~= 0) then
                j.parted, j.why = true, 'the mine mouth would close a way out'
            end
            if j.closes and not j.parted then
                if not dry then w.site.home, w.judged = j.home, game.tick(); GM().save(d) end
                return stage_ok('site', dry)
            end
            why = j.why or 'it cannot close safely'
        end
        if not dry then record_no(d, w.who, why, w.site); table.remove(d.list, i); GM().save(d) end
        return refused(why)
    end
    local j, linked, err = next_work(w, parts)
    local lost = not parts.br or not parts.lv
    if not dry and ((j and linked ~= w.linked_seen) or (lost and (w.tested or w.test or w.round or w.linked_seen))) then
        if j or lost then w.linked_seen = linked end
        if lost then w.tested, w.test, w.round = nil, nil, nil end
        GM().save(d)
    end
    if not j then return wait(err or 'its pieces cannot be read', 'build') end
    if j.wait then return wait(j.wait, j.stage) end
    if j.stage == 'build' then return build_one(d, w, j.pieces[1], gates, dry) end
    if j.stage == 'link' then
        local free = game.mechanisms(w.lever)
        if not free then return wait('the mechanisms can\'t be counted', 'link') end
        if free < 2 + gates then
            return wait(('its link takes 2 mechanisms, %d free'):format(free), 'link', 2 + gates - free)
        end
        if dry then return stage_ok('link', true) end
        if (w.link_jobs or 0) > 12 then
            w.given_up = 'its link was cancelled each time'
            GM().save(d)
            return refused(w.given_up)
        end
        local r, link_err = try(game.link, j.lever, j.bridge)
        if not r or not r.ok then return {ok = false, stage = 'link', error = r and r.error or link_err or 'its link was refused'} end
        w.link_jobs = (w.link_jobs or 0) + 1
        GM().save(d)
        return stage_ok('link')
    end
    if lost or not w.tested then
        if not dry then watch_ensure() end
        return wait('it is tried once in a quiet hour', 'test')
    end
    if w.site.neck and not w.neck_done then return open_neck(d, w, dry) end
    return {ok = false, rejected = true, nothing_to_do = true, stage = 'done', error = 'it stands'}
end

function step(id, opts, dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local pending = {}
    if id == nil then
        for i, w in ipairs(d.list) do
            if not w.given_up then
                local p = GM().pieces(w)
                if not (p.works and w.tested and (not w.site.neck or w.neck_done)) then
                    pending[#pending + 1] = {w = w, i = i, parts = p}
                end
            end
        end
        if #pending == 0 then return {ok = false, nothing_to_do = true, rejected = true} end
        table.sort(pending, function(a, b) return a.w.id < b.w.id end)
    else
        local w, i = find(d, id)
        if not w then return rejected('no such bridge') end
        if w.given_up then return refused(w.given_up) end
        pending[1] = {w = w, i = i}
    end
    if not d.switches.on then return rejected('inner bridges are switched off') end
    local gates = math.max(0, tonumber(opts and opts.gates) or 0)
    local r, door
    for _, job in ipairs(pending) do
        local answer, take = advance(d, job.w, job.i, job.parts or GM().pieces(job.w), gates, dry)
        if not answer.waiting then r = answer; break end
        r, door = r or answer, door or take
    end
    if not dry then
        if r.waiting and door then GM().GAME.take_door(door) end
        reserve(d)
    end
    return r
end

local function crossing_wait(d, w, order)
    local gm, plan = GM(), P()
    local folk, blocked = gm.GAME.folk(), gm.set_tiles(d, w)
    for _, member in ipairs(gm.members(d, w)) do
        local sides = gm.sides(d, member)
        if sides and sides.home and sides.far then
            local span = plan.span(member.site)
            local row = member.site.home == 'near' and span.far or span.near
            local dist = gm.GAME.dist(row, 80, blocked)
            local f = {dangers = {}, folk = {}, home_folk = 0, starving = false, moves = 0, order = order}
            for _, u in ipairs(folk or {}) do
                if sides.home.has(u.x, u.y, u.z) then f.home_folk = f.home_folk + 1
                elseif sides.far.has(u.x, u.y, u.z) then
                    f.folk[#f.folk + 1] = {dist = dist and dist[key(u)], stays = u.stays}
                end
            end
            local want, why = plan.wants(f)
            if want ~= true then
                if type(why) == 'string' and why:find('can still reach', 1, true) then return why end
                if #f.folk > 0 then
                    f.folk = {}
                    if plan.wants(f) == true then return why or 'one of the fort\'s own can still reach it' end
                end
            end
        end
    end
end

local function order_bridge(id, up, why, dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local w = find(d, id)
    if not w then return rejected('no such bridge') end
    if w.given_up then return refused(w.given_up) end
    if not w.tested then return rejected('it has not been tested') end
    if not d.switches.raise then return rejected('raising is switched off') end
    local order = {up = up, why = type(why) == 'string' and why or 'ordered', tick = GM().GAME.tick()}
    local waiting = up and crossing_wait(d, w, order)
    if not dry then w.order = order; GM().save(d); watch_ensure() end
    if waiting then return wait(waiting, 'raise') end
    return {ok = true, id = id, dry_run = dry and true or nil}
end

function raise(id, why, dry) return order_bridge(id, true, why, dry) end
function lower(id, why, dry) return order_bridge(id, false, why, dry) end

local function state_of(w, p, up)
    if w.given_up then return 'given_up' end
    if p.works then
        if not w.tested then return 'testing' end
        return up and 'up' or 'ready'
    end
    return (p.br or p.lv) and 'building' or 'asked'
end

function state(id)
    local d, err = GM().load()
    if not d then return bad(err) end
    local w = find(d, id)
    if not w then return nil end
    local p = GM().pieces(w)
    return state_of(w, p, p.works and w.tested and GM().GAME.up(p.br))
end

function list()
    local d, err = GM().load()
    if not d then return bad(err) end
    local ids = {}
    for _, w in ipairs(d.list) do ids[#ids + 1] = w.id end
    return ids
end

function at(x, y, z)
    local d, err = GM().load()
    if not d then return bad(err) end
    local beside
    for _, w in ipairs(d.list) do
        local s = P().span(w.site)
        for _, p in ipairs(s.tiles) do if same(p, x, y, z) then return w.id end end
        if not beside then
            for _, row in ipairs({s.near, s.far, s.ends}) do
                for _, p in ipairs(row) do if same(p, x, y, z) then beside = w.id; break end end
            end
        end
    end
    return beside
end

function set_switches(t, dry)
    local d, err = GM().load()
    if not d then return bad(err) end
    local changed = {}
    for _, name in ipairs({'on', 'raise'}) do
        local value = type(t) == 'table' and t[name]
        if type(t) == 'table' and type(value) == 'boolean' and d.switches[name] ~= value then
            changed[#changed + 1] = name
            if not dry then d.switches[name] = value end
        end
    end
    if not dry then GM().save(d); watch_start() end
    return {ok = true, changed = changed, dry_run = dry and true or nil}
end

function boxes()
    local d, err = GM().load()
    if not d then return bad(err) end
    local out = {}
    for _, w in ipairs(d.list) do
        local s = P().span(w.site)
        local b = {x1 = s.x, y1 = s.y, x2 = s.x + s.w - 1, y2 = s.y + s.h - 1, z = w.site.z}
        for _, p in ipairs(s.ends) do
            b.x1, b.y1 = math.min(b.x1, p.x), math.min(b.y1, p.y)
            b.x2, b.y2 = math.max(b.x2, p.x), math.max(b.y2, p.y)
        end
        out[#out + 1] = b
    end
    return out
end

function report()
    local d, err = GM().load()
    if not d then return bad(err) end
    local watch, gm = IW(), GM()
    local now = gm.GAME.tick()
    local r = {switches = d.switches, bridges = {}, last = watch.LAST, look_error = watch.LOOK_ERROR}
    local function days(t) return t and math.max(0, now - t) // DAY or nil end
    for _, w in ipairs(d.list) do
        local s, p = w.site, gm.pieces(w)
        local up = p.br and p.br.built and gm.GAME.up(p.br) or false
        local j, linked, read_err
        if not p.br and not p.lv and not w.judged then j = {stage = 'site'}
        else j, linked, read_err = next_work(w, p) end
        j = j or {stage = 'build', wait = read_err}
        if j.stage == 'done' then
            if not w.tested then j.stage, j.wait = 'test', 'it is tried once in a quiet hour'
            elseif s.neck and not w.neck_done then j.stage, j.wait = 'neck', 'the door by the stair gives way to it' end
        end
        local piece = j.pieces and j.pieces[1] or j.waits_for
        linked = not not (p.works or linked)
        r.bridges[#r.bridges + 1] = {id = w.id, who = w.who, set = w.set, x = s.x, y = s.y, z = s.z, level = s.z,
            half = s.half, wide = 2 * s.half + (s.even and 2 or 1), home = s.home, state = state_of(w, p, up), stage = j.stage, wait = j.wait, wants = piece and piece.n,
            mechanisms = not p.lv and 3 or p.lv.built and not linked and not (j.stage == 'link' and j.wait) and 2 or not p.lv.built and 2 or 0, up = up, linked = linked, tested = days(w.tested),
            moves = w.moves or 0, taken_down = w.downs or 0, given_up = w.given_up, round = w.round, neck = w.neck_done, order = w.order,
            days = days(w.since)}
    end
    r.links = pending_links(d)
    for who, no in pairs(d.no) do
        r.refused = r.refused or {}
        r.refused[who] = {why = no.why, retry_days = math.ceil(retry_left(no, now) / DAY)}
    end
    return r
end

function watch_start() return IW().watch_start() end
function watch_ensure() return IW().watch_ensure() end
function look() return IW().look() end
function unload() GM().forget(); SEARCH, DRY_SEARCH = nil, nil; GM().GAME.keep_off(nil); return IW().unload() end
