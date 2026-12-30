from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-worksteps.lua").read_text(encoding="utf-8")


def run(check: str) -> None:
    lua = LuaRuntime()
    load_test = lua.execute("""
        return function(src, check)
            local env = setmetatable({}, {__index = _G})
            env.tile = function(x, y, z)
                return {x1 = x, y1 = y or 0, x2 = x, y2 = y or 0, z = z or 0}
            end
            env.line = function(x)
                local at = env.flood({{x = x, y = 0, z = 0}}, {
                    pass = function(_, y, z) return y == 0 and z == 0 end,
                }, {max = 20})
                return at
            end
            assert(load(src, 'ai-worksteps', 't', env))()
            assert(load(check, 'worksteps test', 't', env))()
        end
    """)
    load_test(SOURCE, check)


@test("A store three tiles away across a wall takes twenty steps around it")
def _() -> None:
    run("""
        local function pass(x, y, z)
            return z == 0 and ((x == 0 or x == 3) and y >= 0 and y <= 9
                or x == 1 and y == 9 or x == 2 and y == 10)
        end
        local at = flood({{x = 0, y = 0, z = 0}}, {pass = pass})
        local store = tile(3)
        assert(at(1, 0, 0) == nil)
        assert(box_steps(at, store, true) == 20 and box_steps(at, store) == 19)
        local total, loads = shop_cost('Mechanics', at, {stone = {store}})
        assert(total == 15 * 2 * 20 and loads == 15)
    """)


@test("A level costs LEVEL and a dearer climb favors the store on the same level")
def _() -> None:
    run("""
        local env = {
            pass = function(x, y, z)
                return y == 0 and (z == 0 and x >= 0 and x <= 6 or z == 1 and x == 0)
            end,
            climb = function(x, y, z) return y == 0 and z == 0 and (x == 0 or x == 6) end,
        }
        local starts = {{x = 0, y = 0, z = 0}}
        local stores = {tile(0, 0, 1), tile(6)}
        local at = flood(starts, env)
        local d, i = nearest(at, stores, true)
        assert(d == LEVEL and i == 1 and at(6, 0, 1) == nil)
        at = flood(starts, env, {level = 8})
        d, i = nearest(at, stores, true)
        assert(d == 6 and i == 2 and at(0, 0, 1) == 8)
        at = flood({{x = 0, y = 0, z = 1}}, env)
        assert(at(0, 0, 0) == LEVEL)
    """)


@test("Input and output loads both include the empty walk back")
def _() -> None:
    run("""
        local total, loads = shop_cost('Masons', line(0), {stone = {tile(3)}, furniture = {tile(5)}})
        assert(total == 30 * 2 * 3 + 30 * 2 * 5 and loads == 60)
        local pairs_ = pairs_of('Masons', ask({on = true, loads = {Masons = 1.5}}))
        assert(#pairs_ == 2 and pairs_[1].way == 'in' and pairs_[1].flag == 'stone' and pairs_[1].loads == 45)
        assert(pairs_[2].way == 'out' and pairs_[2].flag == 'furniture' and pairs_[2].loads == 45)
    """)


@test("Two stores equally near the shop differ by their restocking walks")
def _() -> None:
    run("""
        local shops = {{shop = 'Masons', box = tile(0)}}
        local stair = tile(4)
        local near, near_loads = store_cost('stone', line(4), shops, nil, stair)
        local far, far_loads = store_cost('stone', line(-4), shops, nil, stair)
        assert(near == 30 * 2 * 3 and near_loads == 30 and far_loads == 30)
        assert(far == near + RESTOCK * 30 * 2 * 7)
    """)


@test("The busier pair decides between two workshop sites")
def _() -> None:
    run("""
        local stores = {stone = {tile(-1)}, finished_goods = {tile(11)}}
        local west, west_loads = shop_cost('Craftsdwarfs', line(0), stores)
        local east, east_loads = shop_cost('Craftsdwarfs', line(10), stores)
        assert(west == 380 and east == 580 and west_loads == 40 and east_loads == 40)
        assert(mean(west, west_loads) < mean(east, east_loads))
    """)


@test("Changing a shop's load factor reverses the ranking of two store sites")
def _() -> None:
    run("""
        local shops = {{shop = 'Craftsdwarfs', box = tile(0)}, {shop = 'Mechanics', box = tile(10)}}
        local q = ask({on = true})
        local west, west_loads = store_cost('stone', line(1), shops, nil, nil, q)
        local east, east_loads = store_cost('stone', line(9), shops, nil, nil, q)
        assert(west == 240 and east == 400 and west_loads == 40 and east_loads == 40)
        q = ask({on = true, loads = {Mechanics = 2}})
        west, west_loads = store_cost('stone', line(1), shops, nil, nil, q)
        east, east_loads = store_cost('stone', line(9), shops, nil, nil, q)
        assert(west == 480 and east == 400 and west_loads == 55 and east_loads == 55)
        assert(mean(east, east_loads, q) < mean(west, west_loads, q))
    """)


@test("An unreached store costs MAX and a flag without a store adds no loads")
def _() -> None:
    run("""
        local at = line(0)
        local total, loads = shop_cost('Masons', at, {stone = {tile(1, 0, 1)}, furniture = {}})
        assert(total == 30 * 2 * MAX and loads == 30)
        total, loads = shop_cost('Masons', at, {furniture = {tile(4)}})
        assert(total == 30 * 2 * 4 and loads == 30)
        assert(nearest(at, {tile(1, 0, 1)}, true) == nil)
    """)


@test("A kitchen between the food store and the hall saves serving walks")
def _() -> None:
    run("""
        local stores, eat = {food = {tile(0)}}, {tile(12)}
        local between, loads = shop_cost('Kitchen', line(4), stores, eat, tile(100))
        local away, away_loads = shop_cost('Kitchen', line(-4), stores, eat)
        local served = 25 * KITCHEN_SERVES
        local hauling = 65 * 2 * 4
        assert(between == hauling + served * 2 * 7 and loads == 65 + served)
        assert(away == hauling + served * 2 * 15 and away_loads == loads)
        local total, plain_loads = shop_cost('Kitchen', line(4), stores, {})
        assert(total == hauling and plain_loads == 65)
    """)


@test("Food store service counts the walk to the hall and restocking counts shop inputs")
def _() -> None:
    run("""
        local shops = {{shop = 'Still', box = tile(4)}}
        local at, eat, stair = line(0), {tile(9)}, tile(3)
        local total, loads = store_cost('food', at, shops, eat, stair, ask({on = true, serve = 10}))
        local hauling = 80 * 2 * 3 + RESTOCK * 40 * 2 * 2
        assert(total == hauling + 10 * 2 * 8 and loads == 90)
        total, loads = store_cost('food', at, shops, eat, stair, ask({on = true}))
        assert(total == hauling and loads == 80)
    """)


@test("Mean preserves raw steps and weights the score by pull and seasonal loads")
def _() -> None:
    run("""
        local q = ask({on = true, pull = 2})
        local score, plain = mean(480, 30, q)
        assert(score == 8 and plain == 8)
        score, plain = mean(1440, 90, q)
        assert(score == 12 and plain == 8)
        score, plain = mean(2400, 150, q)
        assert(score == 16 and plain == 8)
        assert(mean(480, 30) == 4 and mean(0, 0, q) == nil)
    """)


@test("The tile and late caps leave partial floods and the cost cap finishes")
def _() -> None:
    run("""
        local start = {x = 0, y = 0, z = 0}
        local env = {pass = function(_, y, z) return y == 0 and z == 0 end}
        local at, seen, complete = flood({start, start}, env, {tiles = 3})
        assert(seen == 3 and not complete and at(0, 0, 0) == 0)
        assert(at(-1, 0, 0) == 1 and at(1, 0, 0) == 1 and at(2, 0, 0) == nil)
        local calls = 0
        at, seen, complete = flood({start}, {pass = function(_, _, z) return z == 0 end}, {
            late = function()
                calls = calls + 1
                return calls == 2
            end,
        })
        assert(calls == 2 and seen == 512 and not complete and at(0, 0, 0) == 0)
        at, seen, complete = flood({start}, env, {max = 2})
        assert(seen == 5 and complete and at(2, 0, 0) == 2 and at(3, 0, 0) == nil)
    """)


@test("Ask enables only true orders and cleans whole settings and factors")
def _() -> None:
    run("""
        assert(ask(nil) == nil and ask('on') == nil and ask({on = 1}) == nil and ask({on = false}) == nil)
        local q = ask({on = true, level = 6.5, pull = 'bad', limit = false, serve = 0 / 0, loads = 'bad'})
        assert(q.level == LEVEL and q.pull == 1 and q.limit == 60 and q.serve == 0 and next(q.factor) == nil)
        q = ask({on = true, level = 25, pull = 0.1, limit = 200, serve = -1,
                 loads = {[1] = 2, Masons = 8, Carpenters = 0, Still = '2', Loom = math.huge, Kitchen = 1.5}})
        assert(q.level == 20 and q.pull == 0.25 and q.limit == MAX and q.serve == 0)
        assert(q.factor.Masons == 4 and q.factor.Carpenters == 0.25 and q.factor.Kitchen == 1.5)
        assert(q.factor[1] == nil and q.factor.Still == nil and q.factor.Loom == nil)
        q = ask({on = true, level = 0, pull = 4, limit = 5, serve = 6000})
        assert(q.level == 1 and q.pull == 3 and q.limit == 20 and q.serve == 5000)
    """)


@test("A later site has to beat the first by more than MOVE")
def _() -> None:
    run("""
        assert(better(20, 20 - MOVE - 0.25))
        assert(not better(20, 20 - MOVE) and not better(20, 20 - MOVE + 0.25))
        assert(not better(20, 20) and not better('20', 12) and not better(20, nil))
    """)


@test("Junk data and failing callbacks leave usable results")
def _() -> None:
    run("""
        local function fail() error('unreadable') end
        local junk = setmetatable({}, {__index = fail, __len = fail, __pairs = fail})
        local at, seen, complete = flood(junk, false, 'bad')
        assert(seen == 0 and complete and at(0, 0, 0) == nil)
        at, seen, complete = flood({'bad', {x = 0 / 0, y = 0, z = 0}, {x = 2, y = 0, z = 0}},
            {pass = fail, climb = fail}, {level = false, tiles = {}, max = 0 / 0, late = 'bad'})
        assert(seen == 1 and complete and at(2, 0, 0) == 0 and at({}, 0, 0) == nil)
        assert(box_steps(fail, tile(0)) == nil and box_steps(at, junk) == nil)
        assert(nearest(at, {false, junk}) == nil and #pairs_of(junk) == 0 and #pairs_of('bad') == 0)
        local total, loads = shop_cost('Masons', false, {stone = {junk}}, junk, junk, junk)
        assert(total == 0 and loads == 0)
        total, loads = store_cost('food', false, {false, {shop = 'Still', box = junk}}, junk, junk, junk)
        assert(total == 0 and loads == 0)
        assert(ask(junk) == nil and mean('4', 2, junk) == nil and mean(4, 0 / 0, junk) == nil)
        assert(not better(0 / 0, 0))
    """)


if __name__ == "__main__":
    sys.exit(finish())
