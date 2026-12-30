from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-shafts.lua").read_text(encoding="utf-8")


def check(source: str) -> None:
    lua = LuaRuntime()
    lua.execute(
        """
        local module_source, test_source = ...
        local store = {}
        local env = setmetatable({store = store}, {__index = _G})
        env.reqscript = function(name)
            assert(name == 'ai-util')
            return {
                site_get = function(key, default)
                    if store[key] == nil then return default end
                    return store[key]
                end,
                site_put = function(key, value)
                    if store.fail then return false, 'save failed' end
                    store[key] = value
                    return true
                end,
            }
        end
        assert(load(module_source, 'ai-shafts', 't', env))()
        assert(load(test_source, 'shaft test', 't', env))()
        """,
        SOURCE,
        source,
    )


@test("clean repairs junk and preserves valid IDs")
def test_clean() -> None:
    check("""
        local empty, changed = clean(false)
        assert(changed == true and empty.v == 1 and empty.next == 1 and #empty.list == 0)
        local rec
        rec, changed = clean({v = '1', next = '8', list = {
            {id = '4', x = '12', y = '-5', z_top = '2', z_bottom = '8', state = 'bad',
             role = 'bad', from = 'bad', of = '2', made = '72', why = false},
            'junk',
            {x = 1, y = 2, z_top = 3},
            {id = 4, x = 1, y = 2, z_top = 3, z_bottom = 1},
            [7] = {id = 8, x = 5, y = 6, z_top = 7, z_bottom = 7},
        }})
        assert(changed == true and rec.v == 1 and rec.next == 10 and #rec.list == 3)
        local s = rec.list[1]
        assert(s.id == 4 and s.x == 12 and s.y == -5 and s.z_top == 8 and s.z_bottom == 2)
        assert(s.state == 'open' and s.role == 'other' and s.from == 'found')
        assert(s.of == 2 and s.made == 72 and s.why == nil)
        assert(#s.steps == 1 and s.steps[1][1] == 0 and s.steps[1][2] == 0)
        assert(rec.list[2].id == 9 and rec.list[3].id == 8)
        local _, changed_again = clean(rec)
        assert(changed_again == false)
    """)


@test("newer records are returned intact and refused by save")
def test_newer() -> None:
    check("""
        local key = 'ai-overseer/shafts'
        local future = {v = '2', data = 'keep this'}
        local rec, changed = clean(future)
        assert(rec == future and changed == 'newer')
        assert(save(future) == false and store[key] == nil)
        store[key] = future
        rec, changed = load()
        assert(rec == future and changed == 'newer')
        assert(put(future, {x = 1, y = 2, z_top = 3, z_bottom = 1}) == nil)
        assert(drop(future, 1) == false and give_way(future, 1, 'test') == false)
        assert(future.list == nil and future.data == 'keep this')
    """)


@test("load and save use the shaft site key and preserve write errors")
def test_persistence() -> None:
    check("""
        local key = 'ai-overseer/shafts'
        local rec, changed = load()
        assert(changed == true and #rec.list == 0)
        local shaft = put(rec, {x = 4, y = 8, z_top = 9, z_bottom = 3})
        assert(save(rec) == true and store[key].list[1].id == shaft.id)
        local loaded
        loaded, changed = load()
        assert(changed == false and loaded.list[1].z_bottom == 3)
        store.fail = true
        local ok, err = save(rec)
        assert(ok == false and err == 'save failed')
    """)


@test("steps are fresh, ordered and bounded, and define the padded box")
def test_steps_and_box() -> None:
    check("""
        local s = {x = 10, y = 20, steps = {{'1', '-1'}, {0, 0}, {-1, 0}, {1, -1}, {2, 0}, 'junk'}}
        local steps = steps_of(s)
        assert(steps ~= s.steps and steps[2] ~= s.steps[1] and #steps == 3)
        assert(steps[1][1] == 0 and steps[1][2] == 0)
        assert(steps[2][1] == 1 and steps[2][2] == -1)
        assert(steps[3][1] == -1 and steps[3][2] == 0)
        assert(is_wide(s) and half(s) == 1)
        assert(#steps_of(nil) == 1 and not is_wide({steps = false}) and half(false) == 0)
        local b = box(s, '2')
        assert(b.x1 == 7 and b.y1 == 17 and b.x2 == 13 and b.y2 == 22)
        b = box({x = 3, y = 5})
        assert(b.x1 == 3 and b.x2 == 3 and b.y1 == 5 and b.y2 == 5)
        assert(box(false) == nil)
    """)


@test("at finds the first active footprint on the requested level")
def test_at() -> None:
    check("""
        local rec = clean({list = {
            {id = 1, x = 9, y = 10, steps = {{1, 0}}, z_top = 9, z_bottom = 4, state = 'kept'},
            {id = 2, x = 9, y = 10, steps = {{1, 0}}, z_top = 9, z_bottom = 4, state = 'given'},
            {id = 3, x = 9, y = 10, steps = {{1, 0}}, z_top = 9, z_bottom = 4, state = 'marked'},
            {id = 4, x = 10, y = 10, z_top = 6, z_bottom = 0, state = 'open'},
        }})
        assert(at(rec, 10, 10) == rec.list[3])
        assert(at(rec, '10', 10, 4) == rec.list[3] and at(rec, 10, 10, 9) == rec.list[3])
        assert(at(rec, 10, 10, 3) == rec.list[4])
        assert(at(rec, 10, 10, 10) == nil and at(rec, 11, 10) == nil)
        assert(at(rec, 10, 10, false) == nil)
    """)


@test("put widens and deepens an active shaft and drop leaves its ID spent")
def test_put_and_drop() -> None:
    check("""
        local rec = clean(nil)
        local first = put(rec, {x = 10, y = 10, z_top = 8, z_bottom = 5, state = 'marked', from = 'extension', made = 17})
        local merged = put(rec, {
            x = 11, y = 10, z_top = 3, z_bottom = 1, steps = {{-1, 0}, {1, 0}},
            state = 'open', role = 'main', from = 'stairwell', made = 99,
        })
        assert(merged == first and merged.id == 1 and #rec.list == 1 and rec.next == 2)
        assert(merged.x == 10 and merged.y == 10 and merged.z_top == 8 and merged.z_bottom == 1)
        assert(#merged.steps == 2 and merged.steps[2][1] == 1 and merged.steps[2][2] == 0)
        assert(at(rec, 12, 10) == nil)
        assert(merged.state == 'open' and merged.role == 'main' and merged.from == 'extension' and merged.made == 17)

        assert(put(rec, {x = 11, y = 10, z_top = 12, z_bottom = 10, state = 'marked'}) == merged)
        assert(merged.state == 'open' and merged.z_top == 12 and merged.z_bottom == 1)
        assert(put(rec, {x = 30, y = 10, z_top = 8, z_bottom = 5}).id == 2)
        assert(put(rec, {x = 10, y = 10}) == nil)
        assert(drop(rec, '1') and not drop(rec, 1) and not drop(false, 2))
        assert(#rec.list == 1 and rec.list[1].id == 2 and rec.next == 3)
        assert(put(rec, {x = 10, y = 10, z_top = 8, z_bottom = 5}).id == 3)
    """)


@test("isolated one-tile stairs six apart keep their original tables and order")
def test_group_singletons() -> None:
    check("""
        local a = {x = 20, y = 30, z_top = 14, z_bottom = 4, count = 5, len = 11, k = 1, citizen_z = 8}
        local b = {x = 26, y = 30, z_top = 14, z_bottom = 4, count = 3, len = 11, k = 2, bottom_shape = 'up'}
        local original = {a, b}
        local result = group(original, nil)
        assert(result ~= original and #result == 2 and result[1] == a and result[2] == b)
        assert(a.steps == nil and b.steps == nil and a.citizen_z == 8 and b.bottom_shape == 'up')
        assert(#group(false, false) == 0)
    """)


@test("a row of three and a plus of five use their middle columns")
def test_group_centres() -> None:
    check("""
        local function col(x, y, count)
            return {x = x, y = y, z_top = 9, z_bottom = 4, count = count, len = 6, k = x * 100 + y}
        end
        local middle = col(11, 10, 3)
        middle.detail = {}
        middle.citizen_z = 6
        local plus = col(30, 30, 5)
        local result = group({
            col(12, 10, 12), col(10, 10, 9), middle,
            col(30, 29, 8), col(31, 30, 7), col(29, 30, 6), col(30, 31, 4), plus,
        })
        assert(#result == 2)
        local a, b = result[1], result[2]
        assert(a ~= middle and a.x == 11 and a.y == 10 and a.count == 12 and a.detail == middle.detail)
        assert(a.citizen_z == 6 and middle.steps == nil and #a.steps == 3)
        assert(a.steps[2][1] == -1 and a.steps[3][1] == 1)
        assert(b ~= plus and b.x == 30 and b.y == 30 and b.count == 8 and #b.steps == 5)
        assert(b.steps[2][1] == 0 and b.steps[2][2] == -1 and b.steps[5][2] == 1)
    """)


@test("group respects recorded anchors, level overlap, anchor ties and large footprints")
def test_group_anchor_and_overlap() -> None:
    check("""
        local function col(x, y, lo, hi, len, k)
            return {x = x, y = y, z_bottom = lo, z_top = hi, len = len, k = k, count = k}
        end
        local a, b, c = col(10, 10, 1, 4, 4, 1), col(11, 10, 3, 6, 4, 2), col(12, 10, 5, 8, 4, 3)
        local d = col(13, 10, 8, 9, 2, 4)
        local rec = clean({list = {
            {x = 12, y = 10, z_top = 8, z_bottom = 5, state = 'kept'},
            {x = 10, y = 10, z_top = 4, z_bottom = 1, state = 'marked'},
        }})
        local result = group({d, c, b, a}, rec)
        -- (each pair shares half its levels; the third is two tiles off the recorded one: a stair of its own)
        assert(#result == 3 and result[1] == d and result[3] == c)
        assert(result[2].x == 10 and result[2].count == 2 and #result[2].steps == 2)
        assert(result[2].steps[2][1] == 1)

        local long = col(20, 20, 1, 6, 6, 8)
        local short = col(21, 21, 1, 4, 4, 2)
        assert(group({short, long})[1].x == 20)
        short.len = long.len
        assert(group({long, short})[1].x == 21)

        local chain = {col(43, 40, 1, 4, 4, 1), col(40, 40, 1, 4, 4, 2),
                       col(41, 40, 1, 4, 4, 3), col(42, 40, 1, 4, 4, 4)}
        result = group(chain)
        assert(#result == 2 and result[1].x == 43 and #result[1].steps == 2 and result[1].count == 4)
        assert(result[1].steps[2][1] == -1 and #result[2].steps == 2)
    """)


@test("kept boxes include the walls and rows describe all states")
def test_kept_boxes_and_rows() -> None:
    check("""
        local rec = clean({list = {
            {id = 2, x = 5, y = 7, z_top = 4, z_bottom = 2, steps = {{1, -1}}, state = 'kept',
             role = 'second', from = 'founding', why = 'stored'},
            {id = 3, x = 8, y = 9, z_top = 6, z_bottom = 1, state = 'given'},
        }})
        local boxes = kept_boxes(rec)
        assert(#boxes == 3 and boxes[1].z == 4 and boxes[2].z == 3 and boxes[3].z == 2)
        for _, b in ipairs(boxes) do
            assert(b.x1 == 4 and b.y1 == 5 and b.x2 == 7 and b.y2 == 8 and b.shaft_kept == 2)
            assert(b.why == 'kept for a second staircase')
        end
        assert(kept_boxes(rec, 'wall buffer')[3].why == 'wall buffer')

        local report = rows(rec)
        local s = report[1]
        assert(#report == 2 and s.id == 2 and s.x == 5 and s.y == 7 and s.wide == 2 and s.top == 4 and s.bottom == 2)
        assert(s.state == 'kept' and s.role == 'second' and s.from == 'founding' and s.why == nil)
        assert(report[2].state == 'given' and report[2].wide == 1)
        assert(#kept_boxes(false) == 0 and #rows(false) == 0)
    """)


@test("an all-sound reserve search is repeatable and varies with the seed")
def test_find_reserve_seed() -> None:
    check("""
        assert(#SPOTS == 8)
        local main, opts = {x = 30, y = 40}, {z_hi = 20, z_lo = 11}
        local function sound(x1, y1, x2, y2, z)
            assert(x2 - x1 == 4 and y2 - y1 == 4 and z >= 11 and z <= 20)
            return true
        end
        local a = assert(find_reserve(main, 7, sound, opts))
        local b = assert(find_reserve(main, 7, sound, opts))
        assert(a.x == b.x and a.y == b.y and a.dir == b.dir and a.along == b.along)
        assert(a.z_top == 20 and a.z_bottom == 11 and a.looked == 56 and a.fits == 56)
        local dx, dy = a.x - main.x, a.y - main.y
        assert((math.abs(dx) == 4 and math.abs(dy) == a.along) or (math.abs(dy) == 4 and math.abs(dx) == a.along))
        assert(a.along >= 10 and a.along <= 16)
        local places, count = {}, 0
        for seed = 0, 11 do
            local spot = assert(find_reserve(main, seed, sound, opts))
            local key = spot.x .. ',' .. spot.y
            if not places[key] then places[key], count = true, count + 1 end
        end
        assert(count >= 3)
    """)


@test("reserve search stays on the sound side and uses a continuous run")
def test_find_reserve_side() -> None:
    check("""
        local main = {x = 0, y = 0}
        local opts = {z_hi = 20, z_lo = 10, near = 10, far = 12}
        local function sound(x1, _, _, y2, z)
            if x1 ~= 2 or y2 > -8 then return false end
            local bottom = y2 == -8 and 13 or (y2 == -9 and 14 or 15)
            return (z <= 17 and z >= bottom) or z == 11
        end
        local a = assert(find_reserve(main, 10, sound, opts))
        assert(a.dir == 'north' and a.x == 4 and a.y == -10 and a.along == 10)
        assert(a.z_top == 17 and a.z_bottom == 13 and a.looked == 24 and a.fits == 1)

        opts.min_levels = 3
        local places = {}
        for seed = 0, 7 do
            local spot = assert(find_reserve(main, seed, sound, opts))
            assert(spot.fits == 3 and (spot.along == 10 or spot.along == 11))
            places[spot.along] = true
        end
        assert(places[10] and places[11])
    """)


@test("reserve search reports no sound ground and honours an early stop")
def test_find_reserve_stop() -> None:
    check("""
        local main, opts = {x = 10, y = 20}, {z_hi = 6, z_lo = 1, near = 10, far = 11}
        local spot, why, looked = find_reserve(main, 1, function() return false end, opts)
        assert(spot == nil and type(why) == 'string' and looked == 16)

        opts.late = function() return true end
        spot, why, looked = find_reserve(main, 1, function() error('looked after stopping') end, opts)
        assert(spot == nil and type(why) == 'string' and looked == 0)

        local checks, calls = 0, 0
        opts.late = function()
            checks = checks + 1
            return checks > 2
        end
        spot = assert(find_reserve(main, 1, function()
            calls = calls + 1
            return true
        end, opts))
        assert(spot.looked == 2 and spot.fits == 2 and calls == 12)
    """)


@test("reserve replaces a kept shaft for the same main and give_way frees its ground")
def test_reserve_and_give_way() -> None:
    check("""
        local rec = clean(nil)
        local main = put(rec, {x = 10, y = 10, z_top = 20, z_bottom = 10, role = 'main'})
        local first = reserve(rec, main, {x = 14, y = 0, z_top = 20, z_bottom = 14}, 70)
        local other = reserve(rec, {id = 40}, {x = 20, y = 14, z_top = 20, z_bottom = 14}, 71)
        local second = reserve(rec, main, {x = 14, y = -1, z_top = 19, z_bottom = 14}, 72)
        assert(#rec.list == 3 and rec.list[1] == main and rec.list[2] == other and rec.list[3] == second)
        assert(second.id > first.id and not drop(rec, first.id) and second.of == main.id and second.made == 72)
        assert(second.state == 'kept' and second.role == 'second' and second.from == 'founding')
        assert(#second.steps == 9 and second.steps[1][1] == 0 and second.steps[1][2] == 0)
        assert(second.steps[2][1] == -1 and second.steps[2][2] == -1)
        assert(second.steps[9][1] == 1 and second.steps[9][2] == 1 and second.steps ~= other.steps)
        assert(#kept_boxes(rec) == 13 and at(rec, second.x, second.y) == nil)

        assert(give_way(rec, second.id, 'hall rerouted'))
        assert(second.state == 'given' and second.why == 'hall rerouted' and #kept_boxes(rec) == 7)
        assert(not give_way(rec, second.id, 'again') and second.why == 'hall rerouted')
        assert(not give_way(rec, main.id, 'active'))
        local third = reserve(rec, main, {x = 14, y = 0, z_top = 20, z_bottom = 14})
        assert(third.id > second.id and #rec.list == 4 and rec.list[3] == second)
    """)


if __name__ == "__main__":
    sys.exit(finish())
