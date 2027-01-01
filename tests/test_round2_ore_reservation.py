"""The site reservation and exact reader before a live caller is eligible to use them."""

import ast
from pathlib import Path

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime

    # Reuse the existing deep guard fake map without running that suite's finish().
    tree = ast.parse((ROOT / "tests" / "test_r41_dig_guard.py").read_text(encoding="utf-8"))
    deep = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(getattr(name, "id", "") == "DEEP" for name in node.targets))
    lua = LuaRuntime(unpack_returned_tuples=True)
    d = lua.execute(deep)
    src = (ROOT / "lua" / "ai-ore-monument.lua").read_text(encoding="utf-8")
    quiet = (ROOT / "lua" / "ai-quiet.lua").read_text(encoding="utf-8")
    return lua.execute(r"""
local src, D, quiet = ...
local W = {D=D, key='ai-overseer/ore-monument', reads=0, writes=0, live=0,
           site=1, records={}, on=true, supplied=true, critical=false}
D.df.tiletype_shape = {[1]='WALL'}
D.df.tiletype.attrs[4].shape = 1
W.record = {inorganic=D.HEMATITE, tiles={}}
for x = 43, 46 do
    D.set(x, 25, 27, {vein=D.HEMATITE, mat='MINERAL'})
    table.insert(W.record.tiles, {x=x, y=25, z=27})
end
D.dfhack.persistent.getSiteData = function(key, default)
    assert(key == W.key)
    W.reads = W.reads + 1
    if W.unreadable then error('cannot read') end
    return W.records[W.site] or default
end
D.dfhack.persistent.saveSiteData = function(key, value)
    assert(key == W.key)
    W.writes = W.writes + 1
    if W.throw then error('cannot write') end
    if W.fail then return false end
    W.records[W.site] = value
    if not W.no_reply then return true end
end
function W.authorize(inorganic)
    assert(inorganic == D.HEMATITE)
    W.live = W.live + 1
    if W.unknown then error('unknown stock') end
    return W.on and W.supplied and not W.critical
end
function W.module()
    local env = setmetatable({df=D.df, dfhack=D.dfhack}, {__index=_G})
    assert(load(src, 'ai-ore-monument', 't', env))()
    return env
end
function W.hall(m)
    D.df.tiletype.attrs[1].shape = 1
    W.settings = {ore_monument_on = true}
    W.hall_reads, W.geometry_reads = 0, 0
    W.projects, W.citizens = {list={}, old_areas={}}, {}
    function W.add_hall(id, left)
        local p = {id=id, phase='done', anchor={x=left-1,y=26}, z=27, links={}}
        for x=left+3,left,-1 do
            table.insert(p.links, {x=x-left+1,y=0})
            D.set(x, 25, 27, {vein=D.HEMATITE,mat='MINERAL'})
        end
        table.insert(W.projects.list, p)
        table.insert(W.citizens, {pos={x=left,y=26,z=27},flags1={caged=false,chained=false}})
    end
    W.add_hall(8,43)
    D.df.global.world.raws.inorganics.all[D.HEMATITE].metal_ore = {mat_index={3}}
    D.df.global.world.jobs = {list={}}
    D.df.job_type = {[1]='DigChannel', [2]='SmoothWall', [3]='DetailWall'}
    local B = {
        projects_read_only = function() W.hall_reads = W.hall_reads + 1; return W.projects end,
        project_areas = function(p) return p.areas or {} end,
        tile_info = function(x,y,z)
            W.geometry_reads = W.geometry_reads + 1
            local t = D.tile(x,y,z)
            if t.missing then return end
            return {shape=t.shape or (y==26 and 'FLOOR' or 'WALL'), material=t.mat, hidden=t.hidden,
                    outside=t.outside, subterranean=t.subterranean ~= false, liquid=t.flow_size>0,
                    aquifer=t.water_table, feature=t.feature_local or t.feature_global, warm=t.warm==true,
                    designated=t.dig~=0, marked=false, smoothed=t.smoothed==true, smoothing=t.smoothing==true,
                    building=t.building==true}
        end,
        walk_group = function() return 1 end,
    }
    local U = {report_citizens=function() return W.citizens end, deep_tile=function(x,y,z) return D.tile(x,y,z).deep end,
               KEEP_OFF={}}
    W.gear = {bars={IRON=51}, all_bars={IRON=51}, forges=1}
    W.announcements = 0
    local gate = {GATES={inside=setmetatable({}, {__index=function() return W.home_reached~=false end})},
                  key=function(x,y,z) return x .. ',' .. y .. ',' .. z end,
                  fort_interior=function() return {group=1,what='founding stair'} end}
    D.dfhack.persistent.deleteSiteData = function(key)
        assert(key==W.key)
        W.records[W.site] = nil
        return true
    end
    D.dfhack.gui = {showAnnouncement=function() W.announcements = W.announcements+1 end}
    function B.qf_try(mode,cells,z,ax,ay,dry)
        assert(mode=='dig' and ax==0 and ay==0)
        local marked = 0
        for _, c in ipairs(cells) do
            assert(c.text=='s' or c.text=='e')
            if dry or not W.skip_all and c.x~=W.skip_x then
                if not dry then W.set(c.x,c.y,z,'smoothing',true) end
                marked = marked + 1
            end
        end
        return true, nil, {dig_designated=marked}
    end
    function B.stat(result,name) return result and result[name] or 0 end
    D.dfhack.buildings = {findAtTile=function() end, findCivzonesAt=function() return {} end}
    D.df.civzone_type = {Bedroom=1, Dormitory=2}
    function W.bed(x,y,z)
        D.df.global.world.buildings = {other={BED=x and {{centerx=x,centery=y,z=z}} or {}}}
        W.zone(x,y,z)
    end
    function W.zone(x,y,z)
        D.dfhack.buildings.findCivzonesAt = function(p)
            return p.x == x and p.y == y and p.z == z and {{type=1,assigned_unit_id=8}} or {}
        end
    end
    D.dfhack.units = {isActive=function(u) return u.inactive ~= true end}
    function W.start_job(x,y,z,kind)
        local list = D.df.global.world.jobs.list
        list.next = {item={pos={x=x,y=y,z=z},job_type=kind}, next=list.next}
    end
    function W.set(x,y,z,field,value) D.set(x,y,z,{[field]=value}) end
    function W.engrave_hall() W.engraved = {['43,26,27'] = true} end
    function W.claim(x,y,z) W.work_boxes = {{x1=x,x2=x,y1=y,y2=y,z=z}} end
    function W.overlap(x,y,z,raw)
        local get = D.maps.getTileBlock
        D.maps.getTileBlock = function(bx,by,bz)
            local block = get(bx,by,bz)
            if bz==z and bx//16==x//16 and by//16==y//16 then
                local first = block.block_events[1]
                block.block_events[#block.block_events+1] = {
                    _cls=first._cls, inorganic_mat=raw, tile_bitmask={[(x & 15)*16+(y & 15)]=true},
                }
            end
            return block
        end
    end
    m.xyz2pos = function(x,y,z) return {x=x,y=y,z=z} end
    local Q = setmetatable({reqscript=function() return U end}, {__index=m})
    assert(load(quiet, 'ai-quiet', 't', Q))()
    m.reqscript = function(name)
        if name=='ai-overseer-settings' then
            return {load_settings=function() return W.settings end, save_settings=function(s) W.settings=s end}
        end
        if name=='ai-util' then return U end
        if name=='ai-builder' then return B end
        if name=='ai-gates' then return gate end
        if name=='ai-military' then return {gear_report=function() return W.gear end} end
        if name=='ai-industry' then return {metals_of=function() return {'IRON'} end} end
        if name=='ai-noble-demands' then return {engravings_on=function() return W.engraved or {} end} end
        if name=='ai-quiet' then return Q end
        if name=='ai-feat-works_finish' then
            return {known=function() return W.work_known~=false end, boxes=function() return W.work_boxes or {} end}
        end
        error(name)
    end
end
return W
""", src, d, quiet)


@test("one ordered site record, independently reloadable and detached from caller data")
def _():
    w = world()
    m = w.module()
    w.no_reply = True
    assert m.reserve(w.record, w.authorize) is True
    assert w.writes == 1
    w.record.tiles[1].x = 0
    m = w.module()
    saved = m.load()
    assert [p.x for p in saved.tiles.values()] == [43, 44, 45, 46]
    saved.tiles[1].x = 0
    saved = m.load()
    assert m.reserve(saved, w.authorize) is True
    saved.tiles[1], saved.tiles[2] = saved.tiles[2], saved.tiles[1]
    assert m.reserve(saved, w.authorize)[0] is False and w.writes == 1
    w.site = 2
    assert m.load() is None and m.lookup(w.authorize)(43, 25, 27) is None
    assert w.writes == 1


@test("preloaded lookup checks stock and walls only at exact 3D coordinates, without save writes")
def _():
    w = world()
    m = w.module()
    assert m.reserve(w.record, w.authorize) is True
    n = w.reads
    lookup = m.lookup(w.authorize)
    w.live, w.D.calls = 0, 0
    assert lookup(43, 25, 28) is None and lookup(47, 25, 27) is None
    assert (w.live, w.D.calls) == (0, 0)
    assert lookup(43, 25, 27) == m.REFUSAL and (w.live, w.D.calls) == (1, 4)
    for field, inactive in (("on", False), ("supplied", False), ("critical", True), ("unknown", True)):
        w[field] = inactive
        assert lookup(43, 25, 27) is None
        w[field] = not inactive
    w.D.tile(46, 25, 27).vein = w.D.ADAM
    assert lookup(43, 25, 27) is None
    w.D.tile(46, 25, 27).vein = w.D.HEMATITE
    assert lookup(43, 25, 27) == m.REFUSAL
    assert w.reads == n + 1 and w.writes == 1
    assert m.lookup()(43, 25, 27) is None


@test("incomplete, changed, unreadable and failed records cannot replace the site reservation")
def _():
    w = world()
    m = w.module()
    assert m.reserve(w.record)[0] is False
    w.record.tiles[4].z = 28
    assert m.reserve(w.record, w.authorize)[0] is False
    w.record.tiles[4].z = 27
    p = w.record.tiles[4]
    w.record.tiles[4] = w.record.tiles[3]
    assert m.reserve(w.record, w.authorize)[0] is False
    w.record.tiles[4] = p
    w.unreadable = True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 0
    w.unreadable, w.fail = False, True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 1 and m.load() is None
    w.fail, w.throw = False, True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 2 and m.load() is None
    w.records[1] = w.record.tiles
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 2


@test("the used indoor hall has one stable possible ore wall group, with no eligible action")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.report is not None, "the existing module has no read-only ore monument diagnostic"
    for _ in range(2):
        report = m.report()
        assert report.enabled is True and report.eligible is False and report.active is False
        assert report.candidate is None and report.possible.inorganic == w.D.HEMATITE
        assert [(p.x, p.y, p.z) for p in report.possible.tiles.values()] == [(x, 25, 27) for x in range(43, 47)]
    assert w.hall_reads == 2 and w.writes == 0
    assert all(w.D.tile(x, 25, 27).dig == 0 for x in range(43, 47))


@test("the diagnostic skips unknown, disconnected, designated, hazardous, gated and claimed faces")
def _():
    cases = {
        "chained citizen": lambda w: setattr(w.citizens[1].flags1, "chained", True),
        "unfinished project": lambda w: setattr(w.projects.list[1], "phase", "dig"),
        "unknown works": lambda w: setattr(w, "work_known", False),
        "hidden wall": lambda w: w.set(44, 25, 27, "hidden", True),
        "dig mark": lambda w: w.set(44, 25, 27, "dig", 1),
        "smooth mark": lambda w: w.set(44, 25, 27, "smoothing", True),
        "mixed ore": lambda w: w.set(44, 25, 27, "vein", w.D.ADAM),
        "unreadable wall": lambda w: w.set(44, 25, 27, "missing", True),
        "aquifer above": lambda w: w.set(44, 25, 28, "water_table", True),
        "damp wall": lambda w: w.set(44, 24, 27, "flow_size", 1),
        "outside exposure": lambda w: w.set(44, 24, 27, "outside", True),
        "cavern exposure": lambda w: w.set(44, 24, 27, "feature_local", True),
        "warm rock": lambda w: w.set(44, 24, 27, "warm", True),
        "deep ore": lambda w: w.set(44, 24, 27, "deep", "raw adamantine"),
        "local gate": lambda w: w.set(44, 26, 27, "building", True),
        "work overlap": lambda w: w.claim(44, 25, 27),
        "smoothing job": lambda w: w.start_job(44, 25, 27, 2),
        "channel job above": lambda w: w.start_job(44, 25, 28, 1),
        "overlapping different ore": lambda w: w.overlap(44, 25, 27, w.D.ADAM),
    }
    for name, change in cases.items():
        w = world()
        m = w.module()
        w.hall(m)
        change(w)
        report = m.report()
        assert report.enabled and report.eligible is False and report.possible is None, name
        assert w.writes == 0


@test("project and coordinate order are stable with two qualifying halls and a newly blocked face")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    w.add_hall(2, 63)
    report = m.report()
    assert [p.x for p in report.possible.tiles.values()] == list(range(63, 67))
    w.projects.list[1], w.projects.list[2] = w.projects.list[2], w.projects.list[1]
    assert [p.x for p in m.report().possible.tiles.values()] == list(range(63, 67))
    w.claim(64, 25, 27)
    assert [p.x for p in m.report().possible.tiles.values()] == list(range(43, 47))
    assert w.writes == 0


@test("switch off reads no hall or map, and a different latest mineral mask makes an exact lock inert")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.reserve(w.record, w.authorize) is True
    lookup = m.lookup(w.authorize)
    assert lookup(43, 25, 27) == m.REFUSAL
    w.overlap(44, 25, 27, w.D.ADAM)
    assert lookup(43, 25, 27) is None
    w.settings.ore_monument_on = False
    report = m.report()
    assert report.enabled is False and report.possible is None
    assert w.hall_reads == 0 and w.geometry_reads == 0 and w.writes == 1


@test("a live vein holds a complete record and retries just the unmarked safe wall")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.live_report is not None, "no live ore monument report"
    row = m.live_report()
    assert row.eligible and row.candidate.inorganic == w.D.HEMATITE and not row.active
    candidate = row.candidate
    dry = m.preserve(candidate, 50, True)
    assert dry.ok and dry.marked == 4 and w.writes == 0 and m.load() is None
    w.skip_x = 43
    result = m.preserve(candidate, 50, False)
    assert result.ok is False and result.reserved is True and result.marked == 3
    assert m.load().bar_floor == 50 and w.writes == 1
    assert [p.x for p in m.load().tiles.values()] == [43, 44, 45, 46]
    assert m.live_lookup()(43, 25, 27) == m.REFUSAL
    assert m.live_report().remaining_unsmoothed and m.live_report().active
    w.skip_x = None
    retry = m.preserve(candidate, 50, False)
    assert retry.ok is True and retry.reserved is True and retry.marked == 1 and w.writes == 1
    assert w.D.tile(43, 25, 27).smoothing is True
    assert all(w.D.tile(x, 25, 27).dig == 0 for x in range(43, 47))
    for x in range(43, 47):
        w.set(x, 25, 27, "smoothing", False)
        w.set(x, 25, 27, "smoothed", True)
    assert not m.live_report().eligible
    w.engrave_hall()
    assert m.preserve(candidate, 50, False).marked == 4
    w.gear.bars.IRON = 49
    assert m.live_lookup()(43, 25, 27) is None
    assert not m.preserve(candidate, 50, False).ok
    assert m.set_on(False, True).ok and w.settings.ore_monument_on is True
    assert m.set_on(False, False).ok and w.settings.ore_monument_on is False
    assert m.live_lookup() is None


@test("a finishing job cannot hide a channel on or above a reserved wall in either order")
def _():
    for z in (27, 28):
        for finish in (2, 3):
            for reverse in (False, True):
                w = world()
                m = w.module()
                w.hall(m)
                w.record.bar_floor = 50
                assert m.reserve(w.record, w.authorize) is True
                jobs = [(27, finish), (z, 1)]
                for level, kind in jobs[::-1] if reverse else jobs:
                    w.start_job(44, 25, level, kind)
                    if kind == finish and not reverse:
                        assert m.preserve(w.record, 50, True).marked == 3
                assert m.live_report().eligible is False
                assert m.preserve(w.record, 50, False).rejected is True and w.writes == 1


@test("a civic zone permits walking the hall but never claiming its ore wall")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    w.zone(44, 26, 27)
    row = m.live_report()
    assert row.eligible and len(row.candidate.tiles) == 4
    w.zone(44, 25, 27)
    assert m.live_report().eligible is False
    assert m.preserve(row.candidate, 50, False).rejected is True and w.writes == 0


@test("a legacy vein resumes its own unfinished walls without locking ordinary mining")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.reserve(w.record, w.authorize) is True
    w.set(44, 25, 27, "smoothed", True)
    row = m.live_report()
    assert row.active and row.eligible and row.remaining_unsmoothed
    assert m.live_lookup() is None and w.writes == 1
    result = m.preserve(row.candidate, 50, False)
    assert result.ok and result.marked == 3 and m.load().bar_floor == 50
    assert m.live_lookup()(44, 25, 27) == m.REFUSAL and w.writes == 2


@test("zero marks remove a new reservation or restore the previous bar floor")
def _():
    for previous in (None, 40):
        w = world()
        m = w.module()
        w.hall(m)
        if previous is not None:
            w.record.bar_floor = previous
            assert m.reserve(w.record, w.authorize) is True
        w.skip_all = True
        result = m.preserve(w.record, 50, False)
        assert result.ok is False and result.marked == 0
        assert result.error == "the game marked none of the vein"
        assert result.reserved is (previous is not None)
        if previous is None:
            assert m.load() is None and m.live_lookup() is None
        else:
            assert m.load().bar_floor == previous
            assert m.live_lookup()(43, 25, 27) == m.REFUSAL
        w.skip_all = False
        retry = m.preserve(w.record, 50, False)
        assert retry.ok and retry.marked == 4 and m.load().bar_floor == 50


@test("a partial second preview made zero marks and restores the previous ore reservation")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.reserve(w.record, w.authorize) is True
    builder = m.reqscript('ai-builder')
    builder.qf_try = m['_G'].load("""return function(_, cells, _, _, _, dry)
        if dry then return true, nil, {dig_designated = #cells} end
        return false, 'dry', {dig_designated = #cells - 1}
    end""")()
    result = m.preserve(w.record, 50, False)
    assert not result.ok and result.marked == 0 and result.reserved
    reloaded = w.module()
    w.hall(reloaded)
    assert reloaded.load().bar_floor is None and reloaded.live_lookup() is None


@test("a legacy vein survives a failed read and reconciles a confirmed loss once")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    assert m.reserve(w.record, w.authorize) is True
    w.set(43, 25, 27, "missing", True)
    m.reconcile()
    assert m.load() is not None and w.announcements == 0
    assert m.live_lookup() is None
    w.set(43, 25, 27, "missing", False)
    assert m.live_report().eligible
    w.set(43, 25, 27, "vein", w.D.ADAM)
    m.reconcile()
    m.reconcile()
    assert m.load() is None and w.announcements == 1


@test("monument engraving shares the hall's rule for nearby assigned beds")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    candidate = m.live_report().candidate
    w.bed(36, 25, 28)
    assert m.preserve(candidate, 50, False).marked == 4
    for x in range(43, 47):
        w.set(x, 25, 27, "smoothing", False)
        w.set(x, 25, 27, "smoothed", True)
    w.engrave_hall()
    assert m.preserve(candidate, 50, True).marked == 2
    assert m.preserve(candidate, 50, False).marked == 2
    w.bed(None, None, None)
    assert m.preserve(candidate, 50, False).marked == 2


@test("unproved home access holds smoothing, and a strayed dig clears the record once")
def _():
    w = world()
    m = w.module()
    w.hall(m)
    candidate = m.live_report().candidate
    w.home_reached = False
    assert not m.preserve(candidate, 50, False).ok and w.writes == 0
    w.home_reached = True
    assert m.preserve(candidate, 50, False).ok
    w.set(43, 25, 27, "vein", w.D.ADAM)
    assert m.live_lookup()(44, 25, 27) is None
    m.reconcile()
    m.reconcile()
    assert m.load() is None and w.announcements == 1


if __name__ == "__main__":
    finish()
