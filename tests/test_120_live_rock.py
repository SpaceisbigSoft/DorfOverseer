"""Fresh ground checks at the staged landmark action boundary."""

import test_x_e1 as fort
from harness import finish, make_test


test = make_test(before=fort._reset)


def ready_cut():
    blueprint = fort.FIX["good_atrium"]
    fort.rock_site(7, 7, 2)
    result = fort.B.build_landmark(fort.lt(blueprint), "S1", fort.meta(), fort.lt(fort.NOW), False)
    assert result.ok, dict(result)
    fort.dig_all()
    fort.furnish_levels(result)
    assert fort.report().stage == "open"
    opening = fort.B.landmarks_data().list[1].open[1]
    cell = opening.waves[1][1]
    return cell.x, cell.y, opening.z


def ready_watch():
    x, y, z = ready_cut()
    assert fort.B.landmark_step(1, False).ok
    fort.LUA.execute("""local B, W, x, y, z = ...
        local record = B.landmarks_data()
        local opening = record.list[1].open[1]
        table.insert(opening.waves[1], {x=x+1,y=y,text='h'})
        opening.wait_on, opening.wait_since = 'wave:1', 1
        assert(B.site_put('ai-overseer/landmarks',record))
        W.set(x+1,y,z,{shape='FLOOR',hidden=false,designated=false})
    """, fort.B, fort.W, x, y, z)
    return x, y, z


def watch_checker():
    return fort.LUA.eval("""function(B)
        local original = B.reqscript
        local steps = {started=0, tick=100000}
        local checker = {
            cells_of=function(cells, z)
                if steps.fail=='cells' then error('channel conversion unavailable') end
                local out = {}
                for i, c in ipairs(cells) do out[i] = {x=c.x,y=c.y,z=z,op='channel'} end
                return out
            end,
            begin=function()
                steps.started = steps.started + 1
                return {calls=0}
            end,
            step=function(s)
                if steps.fail=='read' then error('route read unavailable') end
                s.calls=s.calls+1
                if s.calls>1 then return {} end
            end,
            verdict=function() return true end,
        }
        B.reqscript=function(n) if n=='ai-stages' then return checker end; return original(n) end
        B.now_tick=function() return steps.tick end
        local call=0
        B.os=setmetatable({clock=function() call=call+1; return call end}, {__index=os})
        return steps
    end""")(fort.B)


@test("an aquifer exposed beside the ready wave holds dry and live calls")
def _():
    x, y, z = ready_cut()
    assert fort.B.landmark_step(1, True).ok
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    for dry in (True, False):
        result = fort.B.landmark_step(1, dry)
        assert result.waiting and not result.ok and "aquifer" in result.error, dict(result)
        assert not fort.W.peek(x, y, z).designated
        assert fort.B.landmarks_data().list[1].open[1].wave == 0
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": False}))
    result = fort.B.landmark_step(1, False)
    assert result.ok and result.cut == 1 and fort.W.peek(x, y, z).designated, dict(result)


@test("a new cavern exposure or a changed floor holds the wave")
def _():
    x, y, z = ready_cut()
    fort.W.set(x, y, z - 1, fort.lt({"shape": "EMPTY", "feature_global": True}))
    result = fort.B.landmark_step(1, False)
    assert result.waiting and not result.ok and "cavern" in result.error, dict(result)
    fort.W.set(x, y, z - 1, fort.lt({"shape": "FLOOR", "feature_global": False}))
    fort.W.set(x, y, z, fort.lt({"shape": "WALL"}))
    result = fort.B.landmark_step(1, False)
    assert result.waiting and not result.ok and "floor" in result.error, dict(result)
    assert not fort.W.peek(x, y, z).designated


@test("a landmark retry rechecks warm rock before replacing a lost channel mark")
def _():
    for enabled in (True, False):
        fort._reset()
        x, y, z = ready_cut()
        assert fort.B.landmark_step(1, False).ok
        old_now = fort.B.now_tick
        fort.LUA.execute("""local B, W, x, y, z = ...
            local record = B.landmarks_data()
            local opening = record.list[1].open[1]
            table.insert(opening.waves[1], {x=x+1,y=y,text='h'})
            opening.wait_on, opening.wait_since = 'wave:1', 1
            assert(B.site_put('ai-overseer/landmarks',record))
            W.set(x+1,y,z,{shape='FLOOR',hidden=false,designated=false,warm=true})
            B.now_tick = function() return 100000 end
        """, fort.B, fort.W, x, y, z)
        if not enabled:
            fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
        try:
            assert fort.B.landmark_step(1, False).waiting
            assert fort.W.peek(x, y, z).designated
            assert fort.W.peek(x + 1, y, z).designated is not enabled
            assert fort.B.landmarks_data().list[1].open[1].wait_tries == 1
        finally:
            fort.B.now_tick = old_now


@test("a protected route can hold a staged cut after the hall is dug")
def _():
    x, y, z = ready_cut()
    cells, refusal = fort.B.stage_cells, fort.B.stage_refusal
    fort.B.stage_cells = fort.LUA.eval("function(_, cells) return cells end")
    fort.B.stage_refusal = fort.LUA.eval("""function(kind, cells)
        assert(kind == 'landmark opening' and cells[1].text == 'h')
        return {stage = 'WAY', error = 'it would cut off the only way home'}
    end""")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.waiting and result.live_rock and "way home" in result.error, dict(result)
        assert not fort.W.peek(x, y, z).designated
    finally:
        fort.B.stage_cells, fort.B.stage_refusal = cells, refusal


@test("landmark retry refuses an unreadable stage conversion or verdict")
def _():
    for failure in ("cells", "read", "off"):
        fort._reset()
        x, y, z = ready_watch()
        old = {k: fort.LUA.globals().rawget(fort.B, k) for k in ("reqscript", "now_tick", "os")}
        steps = watch_checker()
        steps.fail = "read" if failure == "off" else failure
        if failure != "off":
            fort.B.site_put(fort.B.STAGES_KEY, fort.lt({}))
        else:
            fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"check_off": True}))
        try:
            reply = fort.B.landmark_step(1, False)
            assert reply.waiting and fort.W.peek(x, y, z).designated, dict(reply)
            assert fort.W.peek(x+1, y, z).designated is (failure == "off")
            assert fort.B.landmarks_data().list[1].open[1].wait_tries == 1
        finally:
            for k, value in old.items():
                fort.B[k] = value


@test("watchdog searches resume inside their cache window or spend one bounded retry")
def _():
    for delay in (1, 7 * 1200):
        fort._reset()
        x, y, z = ready_watch()
        old = {k: fort.LUA.globals().rawget(fort.B, k) for k in ("reqscript", "now_tick", "os")}
        steps = watch_checker()
        fort.B.site_put(fort.B.STAGES_KEY, fort.lt({}))
        try:
            reply = fort.B.landmark_step(1, False)
            assert not reply.ok and reply.rejected and reply.waiting and reply.searching and reply.stage == "opening", dict(reply)
            assert not fort.W.peek(x+1, y, z).designated and steps.started == 1
            steps.tick += delay
            reply = fort.B.landmark_step(1, False)
            assert reply.waiting and not reply.searching and steps.started == 1, dict(reply)
            assert fort.W.peek(x+1, y, z).designated is (delay == 1)
            saved = fort.B.landmarks_data().list[1].open[1]
            assert saved.wait_tries == 1 and saved.wait_since == steps.tick
        finally:
            for k, value in old.items():
                fort.B[k] = value


def check_double_passage(previous_wave):
    x, y, z = ready_watch()
    fields = ("reqscript", "info", "now_tick", "stage_stairs", "stage_starts")
    old = {k: fort.LUA.globals().rawget(fort.B, k) for k in fields}
    configure = fort.LUA.eval("""function(B, W, x, y, z, previous_wave, stage_src, way_src)
        local ways = setmetatable({}, {__index=_G})
        local stage = setmetatable({reqscript=function() return ways end}, {__index=_G})
        assert(load(way_src, 'ai-stages-ways', 't', ways))()
        assert(load(stage_src, 'ai-stages', 't', stage))()
        local function read(xx, yy, zz)
            local shape = 'WALL'
            if zz == z and (yy == y or yy == y+1) and xx >= x-3 and xx <= x+3 then shape = 'FLOOR' end
            if zz == z-1 and xx == x and (yy == y or yy == y+1) then shape = 'FLOOR' end
            if xx == x-3 and yy == y then
                if zz == z then shape = 'STAIR_DOWN' end
                if zz == z-1 then shape = 'STAIR_UP' end
            end
            return {shape=shape, material='STONE', depth=0, aquifer=false, liquid=false,
                    magma=false, warm=false, outside=false, feature=false, hidden=false}
        end
        B.info = read
        B.now_tick = function() return 100000 end
        B.stage_stairs = function() return {{x=x-3,y=y,z_top=z,z_bottom=z-1}} end
        B.stage_starts = function() return {{x=x+2,y=y,z=z}} end
        local previous = B.reqscript
        B.reqscript = function(n) if n == 'ai-stages' then return stage end; return previous(n) end
        local record = B.landmarks_data()
        local opening = record.list[1].open[1]
        local wave = opening.waves[1]
        wave[2] = {x=x,y=y+1,text='h'}
        W.set(x,y+1,z,{shape='FLOOR',hidden=false,designated=false})
        local opts = {stairs=B.stage_stairs(), starts=B.stage_starts}
        local lost = stage.check(stage.cells_of({wave[2]}, z), read, opts)
        assert(lost.ok, tostring(lost.code) .. ': ' .. tostring(lost.words))
        local both = stage.check(stage.cells_of(wave, z), read, opts)
        assert(both.code == 'WAY', tostring(both.code) .. ': ' .. tostring(both.words))
        if previous_wave then
            opening.waves = {{wave[1]}, {wave[2]}}
            opening.wait_tries = B.OPEN_REDIG_MAX
            W.set(x,y,z,{shape='FLOOR',designated=true,dig='Channel'})
        end
        assert(B.site_put('ai-overseer/landmarks',record))
    end""")
    try:
        configure(fort.B, fort.W, x, y, z, previous_wave, *((fort.LUA_DIR / (name + '.lua')).read_text(encoding='utf-8')
                                                           for name in ('ai-stages', 'ai-stages-ways')))
        reply = fort.design_bridge().act_landmark_step(fort.lt({"landmark_id": 1}))
        assert fort.W.peek(x, y, z).designated and not fort.W.peek(x, y+1, z).designated
        assert reply.waiting and reply.rejected and reply.stage == ("open" if previous_wave else "opening"), dict(reply)
        if previous_wave:
            opening = fort.B.landmarks_data().list[1].open[1]
            assert opening.gave_up == 1 and opening.wave == 1
    finally:
        for k, value in old.items():
            fort.B[k] = value


@test("a watchdog's route proof includes the already marked passage")
def _():
    check_double_passage(False)


@test("a new opening wave accounts for the still marked passage from a wave it gave up on")
def _():
    check_double_passage(True)


@test("the watchdog includes active channel marks and jobs on the lower stair passage")
def _():
    for source in ("mark", "job", "unread", "off"):
        fort._reset()
        x, y, z = ready_watch()
        fields = ("reqscript", "info", "now_tick", "stage_stairs", "stage_starts", "df", "job_tiles", "tile_info")
        old = {k: fort.LUA.globals().rawget(fort.B, k) for k in fields}
        try:
            fort.LUA.execute("""local B, W, x, y, z, source, stage_src, way_src = ...
                local ways = setmetatable({}, {__index=_G})
                local stage = setmetatable({reqscript=function() return ways end}, {__index=_G})
                assert(load(way_src, 'ai-stages-ways', 't', ways))()
                assert(load(stage_src, 'ai-stages', 't', stage))()
                local function read(xx, yy, zz)
                    local shape = 'WALL'
                    if yy==y+1 and xx>=x-3 and xx<=x+3 and (zz==z or zz==z-1) then shape='FLOOR' end
                    if yy==y+1 and (xx==x-3 or xx==x+3) then
                        if zz==z then shape='STAIR_DOWN' end
                        if zz==z-1 then shape=xx==x-3 and 'STAIR_UPDOWN' or 'STAIR_UP' end
                        if zz==z-2 and xx==x-3 then shape='STAIR_UP' end
                    end
                    if xx==x and ((yy==y+3 and (zz==z or zz==z-1)) or (yy==y+1 and zz==z-2)) then shape='FLOOR' end
                    return {shape=shape, material='STONE', depth=0, aquifer=false, liquid=false,
                            magma=false, warm=false, outside=false, feature=false, hidden=false}
                end
                B.info = read
                B.now_tick = function() return 100000 end
                B.stage_stairs = function() return {{x=x-3,y=y+1,z_top=z-1,z_bottom=z-2}} end
                B.stage_starts = function() return {{x=x+2,y=y+1,z=z}} end
                local previous = B.reqscript
                B.reqscript = function(n) if n=='ai-stages' then return stage end; return previous(n) end
                local record = B.landmarks_data()
                local hall = record.list[1]
                local lost = {x=x,y=y+1,text='h'}
                local standing = {x=x,y=y+3,text='h'}
                hall.open[1].waves[1] = {standing,lost}
                hall.project_ids[3] = -1
                hall.open[2] = {level=2,z=z-1,waves={{lost}},wave=1,rails={},wait_on='wave:1',wait_since=100000}
                assert(B.site_put('ai-overseer/landmarks',record))
                W.set(x,y+3,z,{shape='FLOOR',hidden=false,designated=true,dig='Channel'})
                W.set(x,y+1,z,{shape='FLOOR',hidden=false,designated=false})
                W.set(x,y+1,z-1,{shape='FLOOR',hidden=false,designated=source~='job',dig=source~='job' and 'Channel' or nil})
                if source=='job' then
                    B.df=setmetatable({job_type={DigChannel=1}},{__index=B.df})
                    local k=x..','..(y+1)..','..(z-1)
                    B.job_tiles=function() return {[k]={job_type=1}} end
                elseif source=='unread' then
                    local tile_info=B.tile_info
                    B.tile_info=function(xx,yy,zz)
                        if xx==x and yy==y+1 and zz==z-1 then return end
                        return tile_info(xx,yy,zz)
                    end
                end
                if source=='off' then B.site_put(B.STAGES_KEY,{live_rock_off=true}) end
                local opts={stairs=B.stage_stairs(),starts=B.stage_starts}
                local chosen=stage.cells_of({standing,lost},z)
                local upper=stage.check(chosen,read,opts)
                assert(upper.ok, tostring(upper.code)..': '..tostring(upper.words))
                chosen[#chosen+1]={x=x,y=y+1,z=z-1,op='channel'}
                local verdict=stage.check(chosen,read,opts)
                assert(verdict.code=='WAY', tostring(verdict.code)..': '..tostring(verdict.words))
            """, fort.B, fort.W, x, y, z, source, *((fort.LUA_DIR / (name + '.lua')).read_text(encoding='utf-8')
                                                   for name in ('ai-stages', 'ai-stages-ways')))
            reply = fort.design_bridge().act_landmark_step(fort.lt({"landmark_id": 1}))
            assert reply.waiting and reply.rejected and reply.stage == "opening", dict(reply)
            assert fort.W.peek(x, y+3, z).designated
            assert fort.W.peek(x, y+1, z-1).designated is (source != "job")
            assert fort.W.peek(x, y+1, z).designated is (source == "off")
        finally:
            for k, value in old.items():
                fort.B[k] = value


@test("switching off stage checks clears the pending watchdog search and retries the lost channel")
def _():
    x, y, z = ready_watch()
    old = {k: fort.LUA.globals().rawget(fort.B, k) for k in ("reqscript", "now_tick", "os", "qf_try")}
    steps = watch_checker()
    action = fort.design_bridge().act_landmark_step
    args = fort.lt({"landmark_id": 1})
    try:
        assert action(args).searching
        assert not fort.W.peek(x+1, y, z).designated and steps.started == 1
        steps.tick += 7 * 1200
        fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"check_off": True}))
        fort.B.qf_try = fort.LUA.eval("""function(original, x, y, z)
            return function(mode, cells, level, ...)
                assert(mode=='dig' and #cells==1 and level==z and cells[1].x==x and cells[1].y==y)
                return original(mode, cells, level, ...)
            end
        end""")(old["qf_try"], x+1, y, z)
        reply = action(args)
        assert reply.waiting and reply.rejected and not reply.searching and steps.started == 1, dict(reply)
        assert fort.W.peek(x, y, z).designated and fort.W.peek(x+1, y, z).designated
        saved = fort.B.landmarks_data().list[1].open[1]
        assert saved.wait_search_at is None and saved.wait_tries == 1
    finally:
        for k, value in old.items():
            fort.B[k] = value


@test("switching live rock off uses the old channel action")
def _():
    x, y, z = ready_cut()
    fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    result = fort.B.landmark_step(1, False)
    assert result.ok and result.cut == 1 and fort.W.peek(x, y, z).designated, dict(result)


@test("an unfinished opening search resumes on the short search retry")
def _():
    ready_cut()
    cells, refusal = fort.B.stage_cells, fort.B.stage_refusal
    fort.B.stage_cells = fort.LUA.eval("function(_, cells) return cells end")
    fort.B.stage_refusal = fort.LUA.eval("function() return {searching = true, error = 'looking for a safe route'} end")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.searching and not result.waiting and not result.live_rock, dict(result)
    finally:
        fort.B.stage_cells, fort.B.stage_refusal = cells, refusal
    assert fort.B.landmark_step(1, False).cut == 1


@test("native landmark and ready-bolt waits survive single and batch action replies")
def _():
    import json
    from bridge import Bridge

    x, y, z = ready_cut()
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    landmark = fort.design_bridge().act_landmark_step
    dispatch_bolts = fort.LUA.execute("""local bolt_src, works_src, defence_src = ...
        local scripts = {}
        local function mod(name, src)
            local env = setmetatable({reqscript=function(n) return scripts[n] end}, {__index=_G})
            assert(load(src, name, 't', env))()
            scripts[name] = env
            return env
        end
        local bolts = mod('ai-ready-bolts', bolt_src)
        bolts.GAME.on=function() return true end
        bolts.GAME.calm=bolts.GAME.on
        bolts.GAME.load=function() return {} end
        bolts.GAME.pile=function() return {} end
        bolts.GAME.site=function() end
        local works = mod('ai-defence-works', works_src)
        works.watch_ensure=function() end
        scripts['ai-defence-breach']={ensure=function() end}
        return mod('ai-feat-defence', defence_src).FEATURE.actions.defence_work
    """, *((fort.LUA_DIR / (n + '.lua')).read_text(encoding='utf-8') for n in
             ('ai-ready-bolts', 'ai-defence-works', 'ai-feat-defence')))

    class Game:
        timeout_s = 2

        def __init__(self):
            self.commands = []

        def dispatch(self, action):
            handler = landmark if action['type'] == 'landmark_step' else dispatch_bolts
            return fort.py(handler(fort.lt(action)))

        def run_json(self, script, command, payload, **_):
            assert script == 'ai-bridge'
            self.commands.append(command)
            action = json.loads(payload)
            if command == 'act':
                return self.dispatch(action)
            assert command == 'batch'
            return {'ok': True, 'results': [self.dispatch(a) for a in action]}

    game = Game()
    bridge = Bridge(game)
    cut = {'type': 'landmark_step', 'landmark_id': 1}
    bolts = {'type': 'defence_work', 'kind': 'ready_bolts'}
    single_cut = bridge.act(cut)
    single_bolts = bridge.act(bolts)
    assert single_cut['waiting'] and single_cut['live_rock'] and single_cut['stage'] == 'open'
    assert single_bolts['waiting'] and 'saved bolt flank' in single_bolts['error']
    bridge.version = {'commands': ['act', 'batch']}
    replies = []
    bridge.defer(cut, lambda reply, error: replies.append((reply, error)))
    assert bridge.act(bolts) == single_bolts
    assert replies == [(single_cut, None)] and game.commands == ['act', 'act', 'batch']


def ready_furniture(*, required=False, legacy=False):
    furniture = [{"x": 21, "y": 21, "text": "s"}, {"x": 21, "y": 23, "text": "s"}]
    floors = [{"z": 80, "walls": [], "floor": [], "furnish": furniture, "place": [], "zone": []}]
    if required:
        floors.append({"z": 81, "furnish": [], "place": [{"x": 20, "y": 20, "text": "f(2x2)"}], "zone": []})
    record = {"landmark_id": 1, "ground": "surface", "stage": "floor", "status": "building", "level": len(floors),
              "surface": floors}
    if legacy:
        floors[-1].update({"walls": [], "floor": []})
    else:
        record.update({"steps": [], "step": 0})
    fort.B.site_put("ai-overseer/landmarks", fort.lt({"next": 2, "list": [record]}))


@test("full-batch furnishing refusals hold the same stage in preview and in a live write")
def _():
    ready_furniture(required=True)
    old = fort.B.qf_try
    refuse = fort.LUA.eval("""function(old, mode_to_refuse) return function(mode, cells, z, x, y, dry, need)
        if mode == mode_to_refuse and dry and need then return false, 'dry' end
        return old(mode, cells, z, x, y, dry, need)
    end end""")
    try:
        for mode in ("build", "place"):
            fort.B.qf_try = refuse(old, mode)
            for dry in (True, False):
                result = fort.B.landmark_step(1, dry)
                assert not result.ok and result.waiting and result.live_rock and result.stage == "floor", dict(result)
                assert len(fort.W.placed) == 0
    finally:
        fort.B.qf_try = old


@test("a late wagon shoulder claim omits one statue and keeps the flank")
def _():
    ready_furniture()
    old = fort.B.wagon_way_at
    fort.B.wagon_way_at = fort.LUA.eval("function(x, y, z) return x == 21 and y == 21 and z == 80 end")
    try:
        dry = fort.B.landmark_step(1, True)
        assert dry.ok and dry.skipped == 1 and len(fort.W.placed) == 0, dict(dry)
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.skipped == 1 and result.placed == 1, dict(result)
        assert [(c.x, c.y) for c in fort.lua_list(fort.W.placed)] == [(21, 23)]
        assert len(fort.B.landmarks_data().list[1].surface[1].furnish) == 1
    finally:
        fort.B.wagon_way_at = old


@test("a required pile's far corner holds all phases of furnishing")
def _():
    ready_furniture(required=True, legacy=True)
    old = fort.B.wagon_way_at
    fort.B.wagon_way_at = fort.LUA.eval("function(x, y, z) return x == 21 and y == 21 and z == 81 end")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.waiting and not result.ok and "wagon" in result.error, dict(result)
        assert len(fort.W.placed) == 0
        assert fort.B.landmarks_data().list[1].stage == "floor"
        fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.placed >= 3, dict(result)
    finally:
        fort.B.wagon_way_at = old


@test("furnishing rereads a wagon route changed outside the cached owner")
def _():
    ready_furniture()
    load = fort.LUA.eval("""function(src, builder)
        local env = setmetatable({reqscript = function() return builder end}, {__index = _G})
        assert(load(src, 'ai-wagon-way', 't', env))()
        return env
    end""")
    way = load((fort.LUA_DIR / "ai-wagon-way.lua").read_text(encoding="utf-8"), fort.B)
    old = fort.B.wagon_way_at
    replace = fort.LUA.eval("""function(way)
        local old = reqscript
        reqscript = function(name) if name == 'ai-wagon-way' then return way end return old(name) end
        return old
    end""")
    old_req = replace(way)
    fort.B.wagon_way_at = way.claimed
    try:
        assert not way.claimed(21, 21, 80)
        fort.B.site_put("ai-overseer/wagon_way", fort.lt({"path": [{"x": 20, "y": 21, "z": 80}]}))
        assert not way.claimed(21, 21, 80), "fixture should have an old cache"
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.skipped == 1, dict(result)
        assert [(c.x, c.y) for c in fort.lua_list(fort.W.placed)] == [(21, 23)]
    finally:
        fort.B.wagon_way_at = old
        fort.LUA.globals().reqscript = old_req


if __name__ == "__main__":
    finish()
