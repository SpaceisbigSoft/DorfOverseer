"""The defence works' separate bolt pile, loader and refill guards."""
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime


@test("ready bolts use a clear loader and keep unsafe refills stopped")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        assert(env.flank, 'missing ready-bolts placement')
        local engine = {x = 10, y = 10, z = 3}
        local loader_open = false
        local function clear(p) return p.x ~= 9 or p.y ~= 10 or loader_open end
        assert(not env.flank(engine, 1, 0, clear))
        loader_open = true
        local p = env.flank(engine, 1, 0, clear)
        assert(p.x == 8 and p.y ~= 10)
        local pile = {settings = {flags = {ammo = true, food = false}}, storage = {max_bins = 4},
                      stockpile_flag = {use_links_only = false}}
        assert(not env.pile_right(pile))
        env.pile_set(pile)
        assert(env.pile_right(pile) and pile.stockpile_flag.use_links_only)
        pile.settings.flags.food = true
        assert(not env.pile_right(pile))
        pile.settings.flags.food = false
        local alarm, linked, canceled, source_ok, enabled = true, false, false, true, true
        env.GAME = {
            calm = function() return not alarm end,
            on = function() return enabled end,
            site = function() return true end,
            source = function() return source_ok end,
            link = function() linked = true end,
            stop = function() linked = false; canceled = true end,
        }
        assert(not env.refill(pile, {}) and not linked and canceled)
        alarm = false
        assert(env.refill(pile, {}) and linked)
        source_ok = false
        assert(not env.refill(pile, {}) and not linked)
        source_ok, enabled = true, false
        assert(not env.refill(pile, {}) and not linked, 'off')
    """, source)


@test("a later dry-front claim can reject one bolt flank or close the loader")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        local blocked
        local defs = {
            ['ai-fire-deck'] = {bolt_approach = function()
                return function() return true end, {x = 12, y = 10, z = 4}, {z = 3}
            end},
            ['ai-thrower-feed'] = {GAME = {engine = function()
                return {centerx = 10, centery = 10, z = 3, resting_orientation = 1}
            end}},
            ['ai-builder'] = {tile_info = function() return {shape = 'FLOOR', outside = false} end,
                              wagon_way_at = function() return false end, tile_taken = function() return false end},
            ['ai-dry-front-claims'] = {blocker = function() return blocked end},
        }
        env.reqscript = function(name) return defs[name] end
        env.dfhack = {buildings = {findAtTile = function() end}}
        env.df = {siegeengine_orientation = {[1] = 'East'}}
        env.xyz2pos = function() end
        local d = {engine = 1}
        local first = assert(env.GAME.site(d))
        blocked = function(x, y, z) return x == first.x and y == first.y and z == first.z + 1 end
        local second = assert(env.GAME.site(d))
        assert(second.y ~= first.y, 'the claimed roof must be kept clear')
        blocked = function(x, y, z) return x == 9 and y == 10 and z == 3 end
        assert(not env.GAME.site(d), 'the loader is claimed')
    """, path.read_text(encoding="utf-8"))


@test("a saved second flank keeps its refill when the preferred flank clears")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        local blocked, pile
        local defs = {
            ['ai-fire-deck'] = {bolt_approach = function()
                return function() return true end, {x = 12, y = 10, z = 4}, {z = 3}
            end},
            ['ai-thrower-feed'] = {GAME = {engine = function()
                return {centerx = 10, centery = 10, z = 3, resting_orientation = 1}
            end}},
            ['ai-builder'] = {tile_info = function() return {shape = 'FLOOR', outside = false} end,
                              wagon_way_at = function() return false end, tile_taken = function(x, y, z)
                                  return pile and x == pile.x1 and y == pile.y1 and z == pile.z or false
                              end},
            ['ai-dry-front-claims'] = {blocker = function() return blocked end},
        }
        env.reqscript = function(name) return assert(defs[name], name) end
        env.dfhack = {buildings = {findAtTile = function() end}}
        env.xyz2pos = function() end
        env.df = {siegeengine_orientation = {[1] = 'East'}, building_type = {Stockpile = 9},
                  building = {find = function(id) if id == 72 then return pile end end}}
        local d = {engine = 1}
        local first = assert(env.GAME.site(d))
        blocked = function(x, y, z) return x == first.x and y == first.y and z == first.z + 1 end
        local p, loader = env.GAME.site(d)
        assert(p and p.y ~= first.y)
        d.pos, d.pile, d.loader = p, 72, loader
        blocked = nil
        local rechecked = env.GAME.site(d)

        pile = {id = 72, x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = p.z, name = 'AI ready bolts',
                getType = function() return 9 end, settings = {flags = {ammo = true, food = false}},
                storage = {max_bins = 0}, stockpile_flag = {use_links_only = true}}
        local linked, enabled = false, true
        env.GAME.load = function() return d end
        env.GAME.calm = function() return true end
        env.GAME.on = function() return enabled end
        env.GAME.source = function(_, q) assert(q.y == p.y); return {} end
        env.GAME.link = function(b) linked = true; b.settings.flags.ammo = true end
        env.GAME.stop = function(b) linked = false; b.settings.flags.ammo = false end
        assert(env.check() and linked, 'reload must keep refilling the saved flank')
        assert(rechecked and rechecked.y == p.y, 'the live recheck must use the dry-checked flank')
        blocked = function(x, y, z) return x == p.x and y == p.y and z == p.z + 1 end
        assert(env.check() and not linked, 'the saved roof can still stop refill')
        blocked = function(x, y, z) return x == loader.x and y == loader.y and z == loader.z end
        assert(env.check() and not linked, 'the loader can still stop refill')
        blocked = nil
        assert(env.check() and linked, 'the same saved flank resumes')
        enabled = false
        assert(env.check() and not linked, 'switch-off still pauses refill')
    """, path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    finish()
