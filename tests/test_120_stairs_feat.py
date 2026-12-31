from __future__ import annotations
import sys
from pathlib import Path
from lupa.lua53 import LuaRuntime
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-feat-stairs.lua").read_text(encoding="utf-8")

LOAD = """
function(src)
    local state = {
        tick = 0, timers = {}, scheduled = 0, reads = 0, writes = 0, finds = 0,
        folk = {}, main = {x = 4, y = 5, z_top = 3, z_bottom = 2},
    }

    local builder = {
        find_main_stair = function()
            state.finds = state.finds + 1
            if state.fail_main then error('stair lookup failed') end
            return state.main
        end,
        stair_plan = function(x, y)
            assert(x == state.main.x and y == state.main.y)
            return state.plan
        end,
        sides_due = function() return state.sides end,
        second_state = function() return state.second end,
        stair_sides = function(dry)
            if state.bad_answer then return false end
            return {ok = true, dry_run = dry}
        end,
        second_stair = function(params, dry)
            state.second_params = params
            return {ok = true, dry_run = dry}
        end,
    }

    local util = {
        abs_tick = function() return state.tick end,
        site_get = function(key, default)
            assert(key == 'ai-overseer/stair-use')
            state.reads = state.reads + 1
            return state.saved or default
        end,
        site_put = function(key, book)
            assert(key == 'ai-overseer/stair-use')
            state.writes = state.writes + 1
            if state.refuse_save then return false, 'save refused' end
            state.saved = book
            return true
        end,
    }

    local env = setmetatable({
        reqscript = function(name)
            if name == 'ai-builder' then return builder end
            if name == 'ai-util' then return util end
            error('unexpected script ' .. name)
        end,
        df = {job_type = {Sleep = 7}},
        dfhack = {
            units = {getCitizens = function(only_citizens)
                assert(only_citizens == true)
                return state.folk
            end},
            timeout = function(ticks, mode, fn)
                assert(ticks == 100 and mode == 'ticks')
                state.scheduled = state.scheduled + 1
                state.timers[state.scheduled] = fn
                return state.scheduled
            end,
            timeout_active = function(id, ...)
                local fn = state.timers[id]
                if select('#', ...) > 0 then state.timers[id] = nil end
                return fn
            end,
        },
    }, {__index = _G})

    function state.citizen(x, y, z, down, job, unconscious)
        return {
            pos = {x = x, y = y, z = z},
            flags1 = {on_ground = down},
            counters = {unconscious = unconscious},
            job = {current_job = job and {job_type = job}},
        }
    end

    function state.fire(id)
        local fn = assert(state.timers[id])
        state.timers[id] = nil
        state.tick = state.tick + 100
        fn()
    end

    assert(load(src, 'ai-feat-stairs', 't', env))()
    return env, state
end
"""


def load_feature():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, state = lua.eval(LOAD)(SOURCE)
    return lua, env, state


@test("stair ground includes the eight neighbors, merges overlaps, and stays capped")
def _():
    lua, env, _state = load_feature()
    one = lua.eval("{{x = 4, y = 5, z_bottom = 2, z_top = 2}}")
    row = lua.eval("{{x = 4, y = 5, z_bottom = 2, z_top = 3, steps = {{0, 0}, {1, 0}, {2, 0}}}}")
    tall = lua.eval("{{x = 4, y = 5, z_bottom = 0, z_top = 900}}")

    single_ground = env.ground_of(one)
    assert len(list(single_ground)) == 9
    assert single_ground[(3 * 4096 + 4) * 4096 + 2] is True

    row_ground = env.ground_of(row)
    for z in (2, 3):
        assert sum(key % 4096 == z for key in row_ground) == 15
    assert len(list(row_ground)) == 30
    assert len(list(env.ground_of(tall))) == 6000


@test("two citizens crowd a stair only when they share a level")
def _():
    lua, env, state = load_feature()
    ground = env.ground_of(lua.table(state.main))
    folk = lua.eval("{{x = 4, y = 5, z = 2}, {x = 5, y = 5, z = 3}, {x = 20, y = 5, z = 2, down = true}}")

    spread = env.count_look(ground, folk)
    assert (spread.most, spread.on, spread.crawl) == (1, 2, 0)
    folk[2].z = 2
    together = env.count_look(ground, folk)
    assert (together.most, together.on, together.crawl) == (2, 2, 0)


@test("the watch counts an awake crawler, caps the sample, and saves through the section")
def _():
    lua, env, state = load_feature()
    feature = env.FEATURE
    section = feature.sections.stairs
    state.folk = lua.table(
        state.citizen(4, 5, 2, True, env.df.job_type.Sleep, 0),
        state.citizen(4, 5, 2, True, None, 5),
        state.citizen(5, 5, 2, True, None, 0),
    )
    outside = state.citizen(20, 5, 2, False, None, 0)
    for i in range(4, 401):
        state.folk[i] = outside
    state.folk[401] = state.citizen(4, 5, 2, True, None, 0)

    feature.ensure()
    state.fire(1)
    state.fire(2)
    assert (state.finds, state.reads, state.writes) == (1, 1, 0)

    use = section().use
    assert (use.looks, use.crowded, use.crawl, use.most) == (2, 0, 2, 1)
    state.fire(3)
    assert section().use.looks == 3
    assert (state.reads, state.writes) == (1, 1)

    finds = state.finds
    state.tick = 1200
    state.fire(4)
    assert state.finds == finds + 1
    assert section().use.looks == 4
    assert state.writes == 2

    feature.on_load()
    assert section().use.looks == 4
    assert (state.reads, state.writes) == (2, 2)


@test("a refused stair sample save is retried on the next report and survives reload")
def _():
    lua, env, state = load_feature()
    feature = env.FEATURE
    section = feature.sections.stairs
    state.folk = lua.table(state.citizen(4, 5, 2, False, None, 0), state.citizen(5, 5, 2, False, None, 0))
    feature.ensure()
    state.fire(1)

    state.refuse_save = True
    assert section().use.crowded == 1 and state.writes == 1 and state.saved is None
    state.refuse_save = False
    assert section().use.crowded == 1 and state.writes == 2 and state.saved.weeks[1].n == 1
    state.fire(2)
    assert section().use.crowded == 2 and state.writes == 2

    feature.on_load()
    assert section().use.crowded == 1 and state.writes == 2


@test("the book keeps twelve weeks and drops future weeks after a rewind")
def _():
    lua, env, _state = load_feature()
    book = lua.eval("{weeks = {'junk'}}")
    for week in range(16):
        book = env.book_look(book, week, lua.table(most=2, crawl=1))
    assert [book.weeks[i].week for i in range(1, 13)] == list(range(4, 16))
    assert len(book.weeks) == 12

    rewound = env.book_look(book, 10, lua.table(most=1, crawl=2))
    assert [rewound.weeks[i].week for i in range(1, 8)] == list(range(4, 11))
    assert len(rewound.weeks) == 7
    row = rewound.weeks[7]
    assert (row.n, row.crowded, row.crawl, row.most) == (2, 1, 3, 2)
    assert book.weeks[7].n == 1 and book.weeks[12].week == 15


@test("summed uses the requested week window and floors both rates")
def _():
    lua, env, _state = load_feature()
    book = None
    for week, most, crawl in ((1, 9, 9), (2, 3, 2), (3, 1, 0), (3, 1, 0), (4, 8, 8)):
        book = env.book_look(book, week, lua.table(most=most, crawl=crawl))
    total = env.summed(book, 3, 2)
    assert (total.looks, total.crowded, total.crawl, total.most) == (3, 1, 2, 3)
    assert (total.pct, total.crawl_1000) == (33, 666)

    empty = env.summed(book, 0, 4)
    assert (empty.looks, empty.crowded, empty.crawl, empty.most) == (0, 0, 0, 0)
    assert empty.pct is None and empty.crawl_1000 is None


@test("ensure keeps one timer and unloading invalidates its callback")
def _():
    _lua, env, state = load_feature()
    feature = env.FEATURE
    feature.ensure()
    feature.ensure()
    assert state.scheduled == 1
    callback = state.timers[1]
    assert callback is not None

    feature.on_unload()
    assert state.timers[1] is None
    callback()
    assert (state.scheduled, state.finds) == (1, 0)


@test("the section reports stair work and still answers when the main lookup throws")
def _():
    lua, env, state = load_feature()
    section = env.FEATURE.sections.stairs
    state.plan = lua.eval("{steps = {{0, 0}, {1, 0}, {2, 0}}, top = 3}")
    state.sides = lua.eval("{cells = {{x = 5}, {x = 6}}, under_way = true, stopped = {z = 3, why = 'blocked'}}")
    state.second = lua.table(state="planned", x=8, y=5, elev_top=3, elev_bottom=2, wide=3)

    main = section().main
    assert (main.x, main.y, main.top, main.bottom, main.wide) == (4, 5, 3, 2, 1)
    assert main.planned == 3
    assert (main.due, main.under_way, main.stopped) == (2, True, "blocked")

    state.fail_main = True
    state.timers[1] = None
    result = section()
    assert result.main is None
    assert result.use.looks == 0 and result.use_12.looks == 0
    assert result.second.state == "planned"
    assert state.scheduled == 2 and state.timers[2] is not None


@test("the actions pass through dry runs and the second stair's form and reason")
def _():
    lua, env, state = load_feature()
    actions = env.FEATURE.actions
    answer = actions.second_stair(lua.table(form="block", reason="é" * 81, dry_run=True))
    assert answer.ok is True and answer.dry_run is True
    assert state.second_params.form == "block"
    assert state.second_params.reason == "é" * 80
    assert state.second_params.dry_run is None

    assert actions.stair_sides(lua.table(dry_run=True)).dry_run is True
    assert actions.stair_sides(lua.table(dry_run=1)).dry_run is False
    state.bad_answer = True
    answer = actions.stair_sides(lua.table())
    assert answer.ok is False and "stair_sides" in answer.error


if __name__ == "__main__":
    sys.exit(finish())
