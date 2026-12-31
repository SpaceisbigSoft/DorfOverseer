"""Recall and restore mining marks without changing jobs or burrows."""
from harness import finish, need_lua, test
from lua_modules_util import LUA_DIR, hub_src


def run(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    lua.execute((LUA_DIR / "ai-mine-recall.lua").read_text(encoding="utf-8"))
    lua.execute("""
        p = {x = 1, y = 2, z = 3}
        q = {x = 2, y = 2, z = 3}
        home = {x = 0, y = 2, z = 3}
        ground = {tiles = {p, q}, home = home}
        marks = {[1] = {dig = 4, marked = true, priority = 2000}}
        people, steps = {}, {}
        game = {
            folk = function() return people end,
            route = function(folk) return steps[folk.id] end,
            mark = function(tile) return marks[tile.x] or {dig = 0, marked = false} end,
            write = function(tile, mark) marks[tile.x] = mark; return true end,
            safe = function() return true end,
            save = function(value) stored = value; return true end,
        }
    """ + body)


def run_game(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    for name in ("ai-mine-recall", "ai-util-helpers", "ai-mine-recall-game", "ai-cavern-way"):
        lua.globals().src = hub_src(f"{name}.lua")
        lua.execute("""
            mods = mods or {}
            local env = setmetatable({PARTS = true}, {__index = _G})
            function reqscript(n) return assert(mods[n], n) end
            assert(load(src, nil, 't', env))()
            mods[...] = env
            mods['ai-util'] = mods['ai-util-helpers']
        """, name)
    lua.execute(r"""
        pure, mine = mods['ai-mine-recall'], mods['ai-mine-recall-game']
        util = mods['ai-util-helpers']
        mods['ai-util'] = util
        function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
        state, people, buildings = {works = {}, recalled = {}}, {}, {}
        function util.site_get(key, fallback)
            local value = key == 'ai-overseer/mine-ground' and state or cavern or fallback
            return clone(value)
        end
        function clone(value)
            if type(value) ~= 'table' then return value end
            local out = {}
            for k, v in pairs(value) do out[k] = clone(v) end
            return out
        end
        function util.site_put(_, value)
            if refuse_save then return false end
            state = clone(value)
            return true
        end
        function util.citizens() return people end
        function util.abs_tick() return 1 end
        function util.dig_forbidden() return forbidden end
        p, q, home = xyz2pos(1, 2, 3), xyz2pos(2, 2, 3), xyz2pos(0, 2, 3)
        function miner(at, name)
            people[1] = {id = 1, pos = at, name = name or 'Urist', body = {wounds = {}}, inventory = {}}
        end
        clock, last, feature_at = 0, 2, math.huge
        os = {clock = function() return clock end}
        mods['ai-gates'] = {
            fort_interior = function() return home end,
            T = function(x)
                if x >= 0 and x <= last and x ~= gap then return {walk = true, feature = x >= feature_at} end
            end,
            interior = function(t) return t.walk and not t.feature and not t.special and not t.hidden end,
            moves = function(x, y, z, t, fn)
                fn(x - 1, y, z); fn(x + 1, y, z)
                if slice then clock = clock + slice end
            end,
        }
        local priority_type = {is_instance = function(_, ev) return ev.priority ~= nil end}
        local dig = {[0] = 'No', 'Default', 'DownStair', 'UpStair', 'UpDownStair',
                     No = 0, Default = 1, DownStair = 2, UpStair = 3, UpDownStair = 4}
        local jobs = {list = {}}
        df = {
            block_square_event_designation_priorityst = priority_type, tile_dig_designation = dig,
            tiletype_shape = {WALL = 1, FLOOR = 2, STAIR_UP = 3},
            tiletype_material = {CONSTRUCTION = 2},
            tiletype = {attrs = {
                {shape = 1, material = 1}, {shape = 2, material = 1}, {shape = 1, material = 2},
                {shape = 3, material = 1}, {shape = 3, material = 2},
            }},
            global = {world = {map = {block_index = {}}, jobs = jobs}},
            job_type = {[1] = 'CarveUpwardStaircase'},
        }
        mods['ai-dig-stale'] = {KINDS = {CarveUpwardStaircase = 'UpStair'}}
        function other_job()
            jobs.list.next = {item = {pos = p, job_type = 1}}
        end
        flags, kinds = {flow_size = 0}, {[1] = 1, [2] = 1}
        local levels = {}
        local function block_at(z)
            if not levels[z] then
                local b = {designation = {}, occupancy = {}, block_events = {}, flags = {}}
                for x = 0, 15 do
                    b.designation[x], b.occupancy[x] = {[2] = {dig = 0}}, {[2] = {dig_marked = false}}
                end
                levels[z] = b
            end
            return levels[z]
        end
        block = block_at(p.z)
        dfhack = {
            df2utf = function(name) return (name:gsub(string.char(130), 'é')) end,
            units = {
                getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end,
                getReadableName = function(u) return u.name end,
                computeMovementSpeed = function() return 900 end,
            },
            maps = {
                getWalkableGroup = function(pos) return groups and groups[pos.x] or 1 end,
                getTileBlock = function(_, _, z) return block_at(z) end,
                getTileType = function(x) return kinds[x] end,
                getTileFlags = function() return flags end,
            },
            buildings = {findAtTile = function(pos) return buildings[pos.x] end},
            job = {
                getWorker = function() end,
                removeJob = function() error('a foreign job was removed') end,
            },
        }
        function work()
            ground = {id = 'ore', kind = 'mine_ore', tiles = {p, q}}
            p.kind, q.kind = 'Default', 'Default'
            state.works.ore = ground
        end
        function cavern_way(top_z, bottom_z)
            local tunnel = {}
            for x = 2, 9 do tunnel[#tunnel + 1] = xyz2pos(x, p.y, bottom_z) end
            cavern = {plan = {top = xyz2pos(p.x, p.y, top_z), bottom_z = bottom_z, tunnel = tunnel}, started = 1}
            ground = mine.grounds()[1]
        end
    """ + body)


@test("recall: nobody on the ground")
def _():
    run("assert(#inspect(ground, game).folk == 0)")


@test("recall: a far dwarf gets a route and travel estimate")
def _():
    run("""
        people = {{id = 1, x = 1, y = 2, z = 3, step_ticks = 12}}
        steps[1] = {home, p}
        local row = inspect(ground, game).folk[1]
        assert(row.id == 1 and row.route[1] == home and row.ticks == 24)
    """)


@test("recall: an unreachable dwarf has no travel estimate")
def _():
    run("""
        people = {{id = 1, x = 1, y = 2, z = 3}}
        local row = inspect(ground, game).folk[1]
        assert(row and not row.route and not row.ticks)
    """)


@test("recall: off-ground dwarves do not count")
def _():
    run("people = {{id = 1, x = 1, y = 2, z = 4}}; assert(#inspect(ground, game).folk == 0)")


@test("recall: report leaves designations and storage alone")
def _():
    run("inspect(ground, game); assert(marks[1].dig == 4 and not stored)")


@test("recall: removes only mining-ground marks and restores the exact fields")
def _():
    run("""
        marks[9] = {dig = 2}
        assert(recall(ground, game, {}).ok and marks[1].dig == 0 and marks[9].dig == 2)
        assert(restore(game, stored).ok)
        assert(marks[1].dig == 4 and marks[1].marked and marks[1].priority == 2000)
    """)


@test("recall: keeps the snapshot across reload and repeated recalls")
def _():
    run("""
        assert(recall(ground, game, {}).ok)
        local before = stored
        assert(recall(ground, game, before).ok)
        assert(restore(game, stored).ok and marks[1].dig == 4)
    """)


@test("recall: persists before taking any mark off")
def _():
    run("game.save = function() return false end; assert(not recall(ground, game, {}).ok and marks[1].dig == 4)")


@test("recall: wounded and carrying dwarves are reported without touching their jobs")
def _():
    run("""
        people = {{id = 1, x = 1, y = 2, z = 3, wounded = true},
                  {id = 2, x = 2, y = 2, z = 3, carrying = true}}
        local folk = inspect(ground, game).folk
        assert(folk[1].wounded and folk[2].carrying and recall(ground, game, {}).ok)
    """)


@test("recall: restore preflights all the marks against the dig guard")
def _():
    run("""
        marks[2] = {dig = 5, marked = false}
        assert(recall(ground, game, {}).ok)
        game.safe = function(tile) return tile.x == 1 end
        assert(not restore(game, stored).ok and marks[1].dig == 0 and marks[2].dig == 0)
    """)


@test("recall: a later designation is left in place")
def _():
    run("""
        assert(recall(ground, game, {}).ok)
        marks[1] = {dig = 2, marked = false}
        assert(not restore(game, stored).ok and marks[1].dig == 2)
    """)


@test("recall: a held dig job keeps its designation")
def _():
    run("""
        local mark = game.mark
        game.mark = function(tile) return mark(tile), tile.x == 1 end
        game.write = function() error('held job was written') end
        assert(recall(ground, game, {}).ok and marks[1].dig == 4 and not stored)
    """)


@test("recall report: a DF name is converted before reaching the bridge")
def _():
    run_game(r"""
        work()
        miner(p, 'D' .. string.char(130) .. 'ri')
        local name = mine.report().folk[1].name
        assert(utf8.len(name) == 4 and name == 'Déri')
    """)


@test("recall report: a single ground reports a deadline and then resumes its walk")
def _():
    run_game("""
        work()
        miner(q)
        slice = 0.2
        local first = mine.report()
        assert(first.grounds == 1 and first.partial and not first.cutoff)
        local row = first.folk[1]
        assert(not row.route and not row.ticks and row.why:find('time', 1, true))
        slice = nil
        local next = mine.report()
        assert(not next.partial and not next.cutoff and next.folk[1].ticks == 18)
    """)


@test("recall report: the node cap is distinct from an exhausted or shut-off walk")
def _():
    run_game("""
        work()
        p.x, last = 6001, 6001
        miner(p)
        local capped = mine.report()
        local row = capped.folk[1]
        assert(capped.cutoff and not capped.partial and not row.ticks and row.why:find('limit', 1, true))
        local again = mine.report()
        assert(again.cutoff and again.folk[1].why == row.why)
        df.global.world.map.block_index = {}
        gap = 3
        local exhausted = mine.report()
        assert(not exhausted.cutoff and not exhausted.partial and exhausted.folk[1].why ~= row.why)
        groups = {[p.x] = 2}
        assert(mine.report().folk[1].why == 'shut off')
    """)


@test("recall report: cavern features can connect cavern work without entering the ore walk")
def _():
    run_game("""
        work()
        cavern_way(4, 3)
        feature_at = 1
        miner(q)
        local report = mine.report()
        assert(report.folk[1].ground:find('cavern_way', 1, true) and report.folk[1].ticks == 18)
        assert(report.folk[2].ground == 'ore' and not report.folk[2].route)
    """)


@test("recall restore: a zero priority on retry matches a saved mark with no event")
def _():
    run_game("""
        work()
        block.designation[1][2].dig, block.designation[2][2].dig = 1, 1
        assert(mine.recall(ground).ok and state.recalled.ore[1].mark.priority == nil)
        local priorities = {{[2] = 5000}, {[2] = 6000}}
        block.block_events[1] = {priority = priorities}
        refuse_save = true
        assert(not mine.restore(ground).ok and priorities[1][2] == 0 and priorities[2][2] == 0)
        refuse_save = false
        assert(mine.restore(ground).ok and state.recalled.ore == nil)
        assert(block.designation[1][2].dig == 1 and block.designation[2][2].dig == 1)
    """)


@test("recall: a different job kind on a matching mark retains its owner")
def _():
    run_game("""
        work()
        block.designation[1][2].dig = 1
        other_job()
        assert(mine.recall(ground).ok and block.designation[1][2].dig == 1 and state.recalled.ore == nil)
    """)


@test("recall restore: mining waits on changed shape, construction, buildings and unread tiles")
def _():
    for changed in ("kinds[2] = 2", "kinds[2] = 3", "buildings[2] = {}", "kinds[2] = nil"):
        run_game("""
            work()
            block.designation[1][2].dig, block.designation[2][2].dig = 1, 1
            assert(mine.recall(ground).ok)
        """ + changed + """
            assert(not mine.restore(ground).ok and #state.recalled.ore == 2)
            assert(block.designation[1][2].dig == 0 and block.designation[2][2].dig == 0)
            kinds[2], buildings[2] = 1, nil
            assert(mine.restore(ground).ok)
        """)


@test("recall restore: the planned down stair on a cavern floor remains legal")
def _():
    run_game("""
        cavern_way(3, 2)
        kinds[1], block.designation[1][2].dig, flags.feature_global = 2, 2, true
        assert(mine.recall(ground).ok and mine.restore(ground, true).ok)
        assert(block.designation[1][2].dig == 2)
    """)


@test("recall restore: only a natural up stair can take the planned cavern stair upgrade")
def _():
    run_game("""
        cavern_way(4, 2)
        kinds[1], block.designation[1][2].dig = 4, df.tile_dig_designation.UpDownStair
        assert(mine.recall(ground).ok and block.designation[1][2].dig == 0)
        local row = state.recalled[ground.id][1]
        assert(pure.key(row.pos) == pure.key(p) and row.mark.dig == df.tile_dig_designation.UpDownStair)
        for _, kind in ipairs({2, 5}) do
            kinds[1] = kind
            assert(not mine.restore(ground).ok and block.designation[1][2].dig == 0)
            assert(#state.recalled[ground.id] == 1)
        end
        kinds[1] = 4
        assert(mine.restore(ground).ok and state.recalled[ground.id] == nil)
        assert(block.designation[1][2].dig == df.tile_dig_designation.UpDownStair)
    """)


@test("recall adapter: the watcher adds a breach guard while ordinary restore keeps the shared guard")
def _():
    run_game("""
        work()
        local reads = 0
        local function reset(incident)
            state.recalled.ore = {{pos = p, mark = {dig = 1, marked = true}}}
            state.incidents = {ore = incident}
        end
        dfhack.maps.getTileFlags = function()
            reads = reads + 1
            return {flow_size = 0, feature_local = true}
        end
        local mark = block.designation[1][2]
        reset()
        assert(not mine.restore(ground, true).ok and reads > 0 and mark.dig == 0)
        reads, forbidden = 0, 'a shared dig guard'
        assert(not mine.restore(ground).ok and reads == 0 and mark.dig == 0)
        forbidden = nil
        assert(mine.restore(ground).ok, 'ordinary recall lost the D1 restore path')
        assert(reads == 0 and mark.dig == 1 and block.occupancy[1][2].dig_marked and not state.recalled.ore)

        mark.dig = 0
        for _, incident in ipairs({{active = true}, {retired = true}}) do
            reset(incident)
            assert(not mine.restore(ground).ok and mark.dig == 0 and state.recalled.ore)
        end
        reset()
        state.works.ore.retire_tiles = {p}
        assert(not mine.restore(ground).ok and mark.dig == 0 and state.recalled.ore)
    """)


if __name__ == "__main__":
    finish()
