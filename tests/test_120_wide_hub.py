from __future__ import annotations
import sys
from pathlib import Path
from lupa.lua53 import LuaRuntime
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402


def run_lua(source):
    lua = LuaRuntime()
    load_module = lua.eval("""
        function(src, name)
            local env = setmetatable({}, {__index = _G})
            assert(load(src, name, 't', env))()
            return env
        end
    """)
    plan, place = (
        load_module((ROOT / "lua" / name).read_text(encoding="utf-8"), "@" + name)
        for name in ("ai-floorplan.lua", "ai-floorplace.lua")
    )
    lua.execute("""
        local plan, place = ...
        local G = plan.grammar{dirs = {'east'}, sides = 'one', lead = 0, ahead = 0, run_min = 4, node = 5}
        local req = {kind = 'bedrooms', tag = 'beds', units = {{w = 2, d = 2}}}

        local function fake_env(open)
            return {
                seed = 0,
                open = open or function() return 'rock' end,
                blocked = function() return false end,
                late = function() return false end,
                probe = function() return true end,
            }
        end

        local function row_step(x, y)
            return y == 0 and x >= -1 and x <= 1
        end

        local function wide_floor(store)
            return plan.new_floor(store, 10, 20, 30, 0, {{-1, 0}, {0, 0}, {1, 0}})
        end
    """ + source, plan, place)


@test("an explicit single stair tile gives the same placement as a plain floor")
def single_step_placement():
    run_lua("""
        local function equal(a, b)
            if type(a) ~= 'table' or type(b) ~= 'table' then return a == b end
            for k, v in pairs(a) do
                if not equal(v, b[k]) then return false end
            end
            for k in pairs(b) do
                if a[k] == nil then return false end
            end
            return true
        end

        local store = plan.new_store()
        local plain = plan.new_floor(store, 10, 20, 30, 0)
        local single = plan.new_floor(store, 10, 20, 30, 0, {{0, 0}})
        assert(plain.steps == nil and single.steps == nil)
        single.steps = {{0, 0}}
        local env = fake_env()
        local first = assert(place.place(plain, req, G, env))
        local second = assert(place.place(single, req, G, env))
        assert(equal(first, second))
        assert(first.runs[1].node == 3 and first.puts[1].u == 2)
        assert(#first.hall == 8 + 3 * first.runs[1].len)
    """)


@test("a wide hub digs around all stair tiles and is reused after commit")
def wide_hub_placement():
    run_lua("""
        local store = plan.new_store()
        local floor = wide_floor(store)
        local env = fake_env(function(x, y)
            return row_step(x, y) and 'bad' or 'rock'
        end)
        local hub_probes = 0
        function env.probe(tiles, _, role)
            if role == 'hall' then
                for _, t in ipairs(tiles) do
                    assert(not row_step(t.x, t.y))
                end
                local t = tiles[1]
                if math.abs(t.x) <= 2 and math.abs(t.y) <= 2 then
                    assert(#tiles == 22)
                    hub_probes = hub_probes + 1
                end
            end
            return true
        end

        local first = assert(place.place(floor, req, G, env))
        assert(#first.runs == 1)
        local run = first.runs[1]
        assert(run.parent == 0 and run.node == 5 and run.dx == 1 and run.dy == 0)
        assert(first.puts[1].u == 4)      -- (a room's corner never meets the hub's)
        assert(#first.statues == 0 and #first.hall_rects == 1)
        local rect = first.hall_rects[1]
        assert(rect.x == 3 and rect.y == -1 and rect.w == run.len and rect.h == 3)
        local dug, hub_count = {}, 0
        for _, t in ipairs(first.hall) do
            assert(not row_step(t.x, t.y))
            local key = t.x .. ',' .. t.y
            assert(not dug[key])
            dug[key] = true
            if math.abs(t.x) <= 2 and math.abs(t.y) <= 2 then
                hub_count = hub_count + 1
            else
                assert(t.x >= 3 and t.x < 3 + run.len and math.abs(t.y) <= 1)
            end
        end
        assert(hub_count == 22 and #first.hall == 22 + 3 * run.len)
        assert(hub_probes == 1)

        local saved = assert(plan.commit(store, floor, first, 1, 1))
        assert(saved.hub == 'dug' and saved.runs[1].node == 5)
        local second = assert(place.place(saved, req, G, env))
        assert(#second.runs == 1 and #second.hall > 0 and #second.statues == 0)
        local reused = second.runs[1]
        assert(reused.id == run.id and reused.parent == 0 and reused.node == 5 and not reused.new)
        assert(reused.len_before == run.len and second.puts[1].run == run.id)
        for _, t in ipairs(second.hall) do
            assert(not row_step(t.x, t.y))
            assert(t.x >= 3 + run.len and math.abs(t.y) <= 1)
        end
        assert(hub_probes == 1)
    """)


@test("a wide survey starts at three and new hub validation checks the outer ring")
def wide_hub_survey_and_validation():
    run_lua("""
        local floor = wide_floor(plan.new_store())
        local env = fake_env(function(x, y)
            return math.max(math.abs(x), math.abs(y)) == 2 and 'bad' or 'rock'
        end)
        local wide = place.survey(floor, G, env)
        local plain = place.survey({}, G, env)
        for _, dir in ipairs({'east', 'south', 'west', 'north'}) do
            assert(plain[dir] == 0 and wide[dir] == place.SURVEY_MAX)
        end

        local refused, why = place.place(floor, req, G, fake_env(function(x, y)
            return x == 2 and y == 2 and 'bad' or 'rock'
        end))
        assert(refused == nil and why == "refused: the stair's hub")
    """)


@test("claims cover the wide hub except for every stair tile")
def wide_hub_claims():
    run_lua("""
        local floor = wide_floor(plan.new_store())
        assert(plan.hub_half(floor) == 2)
        assert(plan.is_step({}, 0, 0))

        local function check_hub(tiles, expected_count)
            local count = 0
            for _, col in pairs(tiles) do
                for _ in pairs(col) do count = count + 1 end
            end
            assert(count == expected_count)
            for x = -2, 2 do
                for y = -2, 2 do
                    assert(plan.is_step(floor, x, y) == row_step(x, y))
                    assert((tiles[x] and tiles[x][y] == true) == not row_step(x, y))
                end
            end
        end

        check_hub(plan.claims(floor), 22)
        floor.runs[1] = {id = 1, parent = 0, ox = 0, oy = 0, dx = 1, dy = 0, len = 1, node = 5}
        local tiles = plan.claims(floor)
        check_hub(tiles, 25)
        for y = -1, 1 do assert(tiles[3][y]) end
    """)


@test("migrate drops junk stair lists and adds a missing stair origin")
def mend_steps():
    run_lua("""
        local function mend(steps)
            local store = plan.new_store()
            local floor = plan.new_floor(store, 10, 20, 30, 0)
            floor.steps = steps
            store.floors[1], store.next = floor, 2
            local repaired, changed, why = plan.migrate(store)
            assert(repaired == store and changed and why == 'repaired')
            return floor
        end

        for _, junk in ipairs({
            false, 'bad', {1}, {{1, 0.5}}, {{2, 0}}, {{'1', 0}}, {{1, 0, 0}},
            {[2] = {1, 0}}, {{1, 0}, extra = {0, 0}},
        }) do
            assert(mend(junk).steps == nil)
        end

        local floor = mend({{-1, 0}, {1, 0}})
        assert(#floor.steps == 3)
        assert(floor.steps[3][1] == 0 and floor.steps[3][2] == 0)
        assert(plan.hub_half(floor) == 2)

        local new = plan.new_floor(plan.new_store(), 10, 20, 30, 0, {{1, 0}})
        assert(#new.steps == 2 and new.steps[2][1] == 0 and new.steps[2][2] == 0)
    """)


if __name__ == "__main__":
    sys.exit(finish())
