"""Recall and restore mining marks without changing jobs or burrows."""
from harness import finish, need_lua, test
from lua_modules_util import LUA_DIR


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


if __name__ == "__main__":
    finish()
