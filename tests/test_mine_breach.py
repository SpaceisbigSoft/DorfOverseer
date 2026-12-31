"""D3 watcher policy with fake game reads and writes."""
from harness import finish, need_lua, test
from lua_modules_util import LUA_DIR


def run(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    lua.execute((LUA_DIR / "ai-mine-breach.lua").read_text(encoding="utf-8"))
    lua.execute("""
        s, v = {}, {on = true, now = 0, caution = 50, clear = false, bridge = true}
        calls = {}
        local function add(x) calls[#calls + 1] = x; return true end
        safety = {outside = {}, egress = true, nearest = 8}
        g = {
            save = function() return add('save') end,
            recall = function() return add('recall') end,
            restore = function() return add('restore') end,
            safety = function() return safety end,
            note = function(names) return add(table.concat(names, ',')) end,
            clear_goods = function() return add('goods') end,
            walls = function(dry) return add(dry and 'dry' or 'wall'), not dry end,
        }
    """ + body)


@test("mine breach: switching off leaves recall and closure idle")
def _():
    run("v.on = false; v.enemy = true; assert(look(s,v,g) == nil and #calls == 0)")


@test("mine breach: a new cave tile recalls first and raises once when clear")
def _():
    run("""
        v.breach = '15,2,3'
        assert(look(s,v,g) == true and calls[2] == 'recall')
        v.up, v.clear = true, true
        assert(look(s,v,g) == false)
        v.up = false
        assert(look(s,v,g) == nil and calls[#calls-1] == 'restore')
        assert(look(s,v,g) == nil)
    """)


@test("mine breach: a foe recalls a branch even before the bridge stands")
def _():
    run("v.enemy, v.bridge = true, false; assert(look(s,v,g) == nil and calls[2] == 'recall')")


@test("mine breach: a dwarf closer than or tied with danger has time to come home")
def _():
    run("""
        v.enemy = true
        safety.outside = {{name='Urist', dist=8}}
        assert(look(s,v,g) == nil)
        v.now = 150
        assert(look(s,v,g) == nil)
    """)


@test("mine breach: a nearer danger waits for a fresh reading 100 ticks later")
def _():
    run("""
        v.enemy = true
        safety.outside = {{name='Urist', dist=12}, {name='Domas', dist=6}}
        assert(look(s,v,g) == nil)
        v.now = 99; assert(look(s,v,g) == nil)
        v.now = 100; assert(look(s,v,g) == true and calls[#calls] == 'Urist,Domas')
    """)


@test("mine breach: a dwarf stepping onto the span during the hold blocks closure")
def _():
    run("""
        v.enemy = true
        safety.outside = {{name='Urist', dist=12}}
        assert(look(s,v,g) == nil)
        v.now, safety.occupied = 100, true
        assert(look(s,v,g) == nil)
    """)


@test("mine breach: an unread dwarf or route never wins a closure race")
def _():
    run("""
        v.enemy = true
        safety.outside = {{name='Urist'}}
        assert(look(s,v,g) == nil)
        v.now = 100; assert(look(s,v,g) == nil)
        safety = nil; assert(look(s,v,g) == nil)
    """)


@test("mine breach: a threat gone or 25 tiles away lets the outsider return")
def _():
    run("""
        v.enemy = true
        assert(look(s,v,g) == true)
        v.up = true
        assert(look(s,v,g) == nil)
        v.enemy, v.clear = false, true
        assert(look(s,v,g) == false)
    """)


@test("mine breach: only 84 ore-free days at Caution 50 starts retirement")
def _():
    run("""
        v.clear, v.empty, v.caution = true, true, 49
        assert(look(s,v,g) == nil and s.empty_at == 0)
        v.now = 84*1200 - 1; assert(look(s,v,g) == nil and #calls == 1)
        v.now = 84*1200; assert(look(s,v,g) == nil and not s.retired)
        v.caution = 50; assert(look(s,v,g) == nil and s.retired)
    """)


@test("mine breach: new ore resets the saved retirement clock")
def _():
    run("""
        v.clear, v.empty = true, true
        look(s,v,g)
        v.now, v.empty = 84*1200, false
        look(s,v,g)
        assert(s.empty_at == nil and not s.retired)
    """)


@test("mine breach: goods are cleared before the branch is recalled and walled")
def _():
    run("""
        s.empty_at, v.now, v.clear, v.empty = 0, 84*1200, true, true
        g.clear_goods = function() return false end
        look(s,v,g)
        assert(not s.retired and #calls == 0)
        g.clear_goods = function() return true end
        look(s,v,g)
        assert(s.retired and table.concat(calls, ',') == 'recall,dry,wall,save')
    """)


@test("mine breach: the fort's only way out blocks both raise and permanent walls")
def _():
    run("""
        safety.egress = false
        v.enemy = true
        assert(look(s,v,g) == nil)
        s = {empty_at=0}
        v.enemy, v.clear, v.empty, v.now = false, true, true, 84*1200
        look(s,v,g)
        assert(not s.retired and calls[2] == 'recall')
    """)


@test("mine breach: an unsafe recalled mark can stay saved through safe empty-mine retirement")
def _():
    run("""
        s.active, v.clear, v.empty = true, true, true
        local attempts, standing = 0, false
        g.restore = function() attempts = attempts + 1; return false end
        g.walls = function(dry)
            if not dry then v.retiring = true end
            return true, standing
        end
        look(s,v,g)
        assert(s.empty_at == 0 and not v.retiring and attempts == 1)
        v.now, safety.egress = 84*1200, false
        look(s,v,g)
        assert(not s.retired and not v.retiring and attempts == 2)
        safety.egress = true
        look(s,v,g)
        assert(not s.retired and v.retiring and attempts == 3)
        standing = true
        look(s,v,g)
        assert(s.retired and s.walls_confirmed and attempts == 3)
    """)


def watched_mine():
    from inner_world import Inner

    w = Inner()
    bridge = w.ready(who="mine")
    src = {n: (LUA_DIR / f"ai-mine-{n}.lua").read_text() for n in ("breach", "egress", "breach-game")}
    w.lua.execute("""
        local w, src, id = ...
        local key = 'test/mine'
        w.site[key] = {
            works = {mine = {id = 'mine', bridge = id, site = {x=48,y=50,z=100,dx=1,dy=0,half=1,home='near'},
                             tiles = {{x=62,y=50,z=100},{x=63,y=50,z=100}},
                             released = true}},
            recalled = {},
        }
        w.mods['ai-overseer-settings'] = {
            load_settings = function() return {mine_breach_on = not w.mine_off} end,
            effective = function() return w.mine_caution or 0 end,
        }
        w.mods['ai-mine-recall-game'] = {
            load = function() return w.U.site_get(key, {}) end,
            grounds = function(d) return {d.works.mine} end,
            save = function(d) w.U.site_put(key, d); return true end,
            home = function() return {x=44,y=50,z=100} end,
            folk = function()
                local out = {}
                for i, u in ipairs(w.folk) do
                    out[i] = {id=i, name='Urist ' .. i, x=u.pos.x, y=u.pos.y, z=u.pos.z}
                end
                return out
            end,
            recall = function(plan)
                local d = w.U.site_get(key, {})
                d.recalled[plan.id] = d.recalled[plan.id] or {{pos=plan.tiles[1], mark={dig=1}}}
                w.U.site_put(key, d)
                w.recalls = (w.recalls or 0) + 1
                return {ok=true}
            end,
            restore = function(plan)
                local d = w.U.site_get(key, {})
                d.recalled[plan.id] = nil
                w.U.site_put(key, d)
                w.restores = (w.restores or 0) + 1
                return {ok=true}
            end,
        }
        w.G.visible_dangers = function()
            local out = {}
            for _, p in ipairs(w.dangers) do out[#out+1] = {pos=p} end
            return out, 0
        end
        for _, n in ipairs({'breach','egress','breach-game'}) do w.load('ai-mine-' .. n, src[n]) end
    """, w.W, w.lt(src), bridge)
    return w


@test("mine breach watcher: a foe recalls within an hour, shuts for danger and lowers at 25")
def _():
    w = watched_mine()
    w.foe(62, 50, 100)
    w.pass_(50)
    assert w.W.recalls and w.up() is True, w.W.IW.LOOK_ERROR
    w.foe(72, 50, 100)
    w.pass_(50)
    assert w.up() is True
    w.foe(73, 50, 100)
    w.pass_(100)
    assert w.up() is False and w.W.restores
    assert w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: the edge proof distinguishes a new wall from an open outlet")
def _():
    w = watched_mine()
    w.W.set(24, 24, 50, 50, 100, "WALL")
    w.foe(62, 50, 100)
    w.pass_(150)
    assert w.W.recalls and w.up() is False and w.W.IW.LOOK_ERROR is None
    w.W.set(24, 24, 50, 50, 100, "FLOOR")
    w.pass_(1400)
    assert w.up() is True and w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: a loose item holds quiet closure, but an urgent empty span can raise")
def _():
    w = watched_mine()
    w.W.items = 1
    w.W.set(64, 64, 50, 50, 100, "FLOOR", w.lt({"feature": True}))
    w.W.changed()
    pulls = w.W.pulls
    w.pass_(50)
    assert w.W.recalls and w.up() is False and w.W.pulls == pulls
    miner = w.W.dwarf(48, 50, 100)
    w.foe(62, 50, 100)
    w.pass_(100)
    assert w.up() is False and w.W.pulls == pulls
    w.W.folk[miner].pos = w.lt({"x": 44, "y": 50, "z": 100})
    w.pass_(100)
    assert w.up() is True and w.W.pulls == pulls + 1, (w.up(), w.W.pulls, w.W.IW.LOOK_ERROR)


@test("mine breach watcher: a distant enemy on owned mining ground keeps recall active")
def _():
    w = watched_mine()
    w.lua.execute("""
        local w = ...
        local tiles = w.site['test/mine'].works.mine.tiles
        tiles[#tiles + 1] = {x=74,y=50,z=100}
    """, w.W)
    w.foe(62, 50, 100)
    w.pass_(50)
    assert w.up() is True and w.W.recalls
    w.foe(74, 50, 100)
    w.pass_(200)
    saved = w.W.site["test/mine"]
    assert saved.incidents.mine.active and saved.recalled.mine is not None
    assert w.W.restores is None and w.up() is False, w.W.IW.LOOK_ERROR
    w.foe(73, 50, 100)
    w.pass_(150)
    assert w.up() is False and w.W.restores
    assert w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: off suppresses the recall and bridge action")
def _():
    w = watched_mine()
    w.W.mine_off = True
    w.foe(62, 50, 100)
    w.pass_(100)
    assert w.W.recalls is None and w.up() is False and w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: reload restarts the 100 tick check and names the outsider")
def _():
    w = watched_mine()
    w.W.dwarf(65, 50, 100)
    w.foe(62, 50, 100)
    w.pass_(50)
    assert w.up() is False
    w.reload()
    w.pass_(75)
    assert w.up() is False
    w.pass_(100)
    assert w.up() is True
    assert any("Urist 7" in line for line in w.W.lines.values())
    assert w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: a miner across a cavern boundary prevents a premature raise")
def _():
    w = watched_mine()
    w.W.set(66, 68, 50, 50, 100, "FLOOR", w.lt({"feature": True}))
    w.W.changed()
    miner = w.W.dwarf(68, 50, 100)
    pulls = w.W.pulls
    w.foe(62, 50, 100)
    w.pass_(200)
    assert w.W.recalls and w.up() is False and w.W.pulls == pulls, (w.up(), w.W.pulls, w.W.IW.LOOK_ERROR)
    w.W.folk[miner].pos = w.lt({"x": 44, "y": 50, "z": 100})
    w.pass_(100)
    assert w.up() is True and w.W.pulls == pulls + 1 and w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: simultaneous raises leave a shared way out")
def _():
    w = watched_mine()
    w.W.set(66, 78, 50, 50, 100, "FLOOR")
    w.W.set(79, 80, 50, 50, 100, "FLOOR", w.lt({"outside": True}))
    w.W.changed()
    w.W.scan()
    other = w.ready(who="neck", x=27, y=50, z=100, half=0, home="far")
    w.pass_(2400)
    w.W.set(64, 64, 51, 51, 100, "FLOOR", w.lt({"feature": True}))
    w.W.changed()
    assert w.do("raise", other, "test the other outlet")["ok"]
    for _ in range(4):
        w.pass_(25)
        assert (w.do("state", 1), w.do("state", other)) != ("up", "up"), "both exits closed together"

    w.W.set(44, 44, 58, 78, 100, "FLOOR")
    w.W.set(44, 44, 79, 80, 100, "FLOOR", w.lt({"outside": True}))
    w.W.changed()
    for _ in range(20):
        w.pass_(25)
        if (w.do("state", 1), w.do("state", other)) == ("up", "up"):
            break
    else:
        assert False, "the new independent outlet did not release the combined hold"
    assert w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: retirement resumes partial walls across reload and waits for standing walls")
def _():
    w = watched_mine()
    w.W.mine_caution = 50
    w.pass_(50)
    w.lua.execute("""
        local w = ...
        local d = w.site['test/mine']
        d.incidents.mine.empty_at = w.tick - 84*1200
        local dig_keep_off = w.U.dig_keep_off
        w.U.dig_keep_off = function(name, tiles, why)
            if name == 'mine_breach' then w.retire_reserved = tiles else dig_keep_off(name, tiles, why) end
        end
        local tiles = d.works.mine.tiles
        tiles[#tiles + 1] = {x=69,y=50,z=100}
        w.set(69,69,50,50,100,'FLOOR')
        w.dfh.maps.getTileBlock = function() return {items = {}} end
        w.df.building_type = {Construction=1}
        w.df.construction_type = {Wall=2}
        local wall = {getType=function() return 1 end, getSubtype=function() return 2 end}
        w.pending_walls = {}
        local find = w.dfh.buildings.findAtTile
        w.dfh.buildings.findAtTile = function(p)
            if p.y == 50 and p.z == 100 and w.pending_walls[p.x] then return wall end
            return find(p)
        end
        w.mods['ai-builder'] = {
            tile_info = w.tile,
            stat = function(stats) return stats end,
            quickfort_apply = function(mode, cells, z, a, b, verb, dry)
                assert(mode == 'build' and z == 100)
                if dry then w.wall_dry = true; return w.test_block and 0 or #cells end
                assert(w.wall_dry)
                local count = w.partial and 1 or #cells
                for i = 1, count do
                    local x = cells[i].x
                    assert(not w.pending_walls[x] and (x == 62 or x == 63 or x == 69))
                    w.pending_walls[x] = true
                end
                w.wall_live = (w.wall_live or 0) + count
                return count
            end,
        }
    """, w.W)
    w.W.test_block = True
    w.pass_(50)
    assert w.W.wall_dry is True and w.W.wall_live is None, w.W.IW.LOOK_ERROR
    w.W.test_block = False
    w.W.partial = True
    w.pass_(50)
    assert w.W.wall_live == 1 and not w.W.site["test/mine"].incidents.mine.retired
    assert set(w.W.retire_reserved or {}) == {"62,50,100", "63,50,100"}
    miner = w.W.dwarf(65, 50, 100)
    w.W.site["test/mine"].incidents.mine.retired = True  # The old watcher booked the planned walls as complete.
    w.do("unload")
    assert w.W.retire_reserved is None
    w.W.mine_off = True
    w.reload()
    w.pass_(75)
    assert set(w.W.retire_reserved or {}) == {"62,50,100", "63,50,100"}
    assert w.W.wall_live == 1
    w.W.mine_off = False
    w.W.partial = False
    w.W.set(70, 70, 50, 50, 100, "FLOOR")
    w.W.changed()
    w.pass_(100)
    assert w.W.wall_live == 1 and not w.W.site["test/mine"].incidents.mine.retired
    w.W.folk[miner].pos = w.lt({"x": 44, "y": 50, "z": 100})
    w.pass_(200)
    assert w.W.wall_live == 3 and w.W.pending_walls[69] is True
    assert set(w.W.retire_reserved or {}) == {"62,50,100", "63,50,100", "69,50,100"}
    assert not w.W.site["test/mine"].incidents.mine.retired
    w.W.set(62, 63, 50, 50, 100, "WALL")
    w.W.changed()
    w.pass_(75)
    assert not w.W.site["test/mine"].incidents.mine.retired
    w.W.set(69, 69, 50, 50, 100, "WALL")
    w.W.changed()
    w.pass_(75)
    assert w.W.site["test/mine"].incidents.mine.walls_confirmed
    assert w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: goods and ambiguous dump destinations hold retirement")
def _():
    w = watched_mine()
    w.W.mine_caution = 50
    w.pass_(50)
    w.lua.execute("""
        local w = ...
        w.site['test/mine'].incidents.mine.empty_at = w.tick - 84*1200
        w.goods = {flags={on_ground=true}}
        w.mine_items = {1}
        w.df.item = {find=function(id) assert(id == 1); return w.goods end}
        w.dfh.items = {getPosition=function() return 63,50,100 end}
        w.dfh.maps.getTileBlock = function() return {items=w.mine_items} end
        w.mods['ai-builder'] = {
            tile_info = w.tile,
            dump_zones = function()
                local zones = {{x1=44, x2=44, y1=50, y2=50, z=100}}
                if w.far_dump then zones[2] = {x1=65, x2=65, y1=50, y2=50, z=100} end
                return zones
            end,
            stat = function(stats) return stats end,
            quickfort_apply = function(mode, cells, z, a, b, verb, dry)
                assert(mode == 'build' and z == 100)
                if not dry then w.wall_live = true end
                return #cells
            end,
        }
    """, w.W)
    w.W.far_dump = True
    w.pass_(50)
    assert not w.W.goods.flags.dump and not w.W.wall_live, "one home dump does not select the native haul destination"
    w.W.far_dump = False

    for flag in ("artifact", "forbid", "in_job"):
        w.W.goods.flags[flag] = True
        w.pass_(50)
        assert not w.W.goods.flags.dump and not w.W.wall_live, f"retirement failed to hold for {flag}"
        w.W.goods.flags[flag] = None

    w.pass_(50)
    assert w.W.goods.flags.dump and not w.W.wall_live, "a marked item is still physically beyond the wall"
    w.W.mine_items = w.lt([])
    w.pass_(50)
    assert w.W.wall_live and w.W.IW.LOOK_ERROR is None


@test("mine breach watcher: reload rechecks the outlet and retries a new independent route")
def _():
    w = watched_mine()
    w.W.dwarf(65, 50, 100)
    w.foe(62, 50, 100)
    w.pass_(50)
    w.reload()
    w.W.set(24, 24, 50, 50, 100, "WALL")
    w.pass_(175)
    assert w.up() is False and w.W.IW.LOOK_ERROR is None

    # A surface project opens a second outlet via its own gate.
    w.W.set(40, 40, 58, 80, 100, "FLOOR")
    w.W.set(40, 40, 80, 80, 100, "FLOOR", w.lt({"outside": True}))
    w.lua.execute("""
        local w = ...
        w.G.gate_buildings = function()
            return {{id=1800, x1=40, x2=40, y1=65, y2=65, z=100, closed=false}}
        end
    """, w.W)
    w.pass_(225)
    assert w.up() is True and w.W.IW.LOOK_ERROR is None


@test("mine egress: reaching the node cap signals exhaustion, unlike a time slice")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    lua.execute((LUA_DIR / "ai-mine-egress.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local home = {x=10,y=10,z=1}
        local search = new(home, 30, 30, {})
        local game = {
            T = function() return {walk=true} end,
            moves = function(x,y,z,_,add) add(x+1,y,z) end,
        }
        local ok, stale, exhausted = step(search, game, 0)
        assert(not ok and not stale and not exhausted)
        search.count = 19999
        ok, stale, exhausted = step(search, game, math.huge)
        assert(search.count == 20000 and not ok and not stale and exhausted,
               'the node cap must report an exhausted search')
    """)


@test("mine breach watcher: a stale bridge ID cannot raise a bridge at another mouth")
def _():
    w = watched_mine()
    w.W.dwarf(65, 50, 100)
    w.foe(62, 50, 100)
    w.pass_(50)
    w.W.site["test/mine"].works.mine.site.x = 47
    w.reload()
    pulls = w.W.pulls
    w.pass_(175)
    assert w.W.recalls and w.up() is False and w.W.pulls == pulls
    assert w.W.site["test/mine"].recalled.mine[1].mark.dig == 1

    # The right mouth returns. Start a new recheck and retry a failed restore.
    w.lua.execute("""
        local w = ...
        w.site['test/mine'].works.mine.site.x = 48
        local m = w.mods['ai-mine-recall-game']
        local restore = m.restore
        m.restore = function(plan)
            if not w.restore_failed then w.restore_failed = true; return {ok=false} end
            return restore(plan)
        end
    """, w.W)
    w.pass_(75)
    assert w.up() is False
    w.pass_(100)
    assert w.up() is True
    w.foe()
    w.pass_(150)
    assert w.up() is False and w.W.restore_failed and w.W.restores
    assert not w.W.site["test/mine"].incidents.mine.active
    assert w.W.site["test/mine"].recalled.mine is None
    assert w.W.IW.LOOK_ERROR is None


if __name__ == "__main__":
    finish()
