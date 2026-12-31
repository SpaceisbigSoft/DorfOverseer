"""Tile diagnostics for tall rock halls, with Python and Lua parity."""

import json
import sys
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import finish, test
from lua_modules_util import module_src

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hall_check  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: these tests need the lupa package")
    sys.exit(0)

LUA = LuaRuntime(unpack_returned_tuples=True)
load_blueprints = LUA.eval("""function(layouts, blueprints)
    local lay = setmetatable({}, {__index = _G})
    assert(load(layouts, 'ai-layouts', 't', lay))()
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function(name)
        assert(name == 'ai-layouts', name)
        return lay
    end
    assert(load(blueprints, 'ai-blueprints', 't', env))()
    return env
end""")
BP = load_blueprints(module_src("ai-layouts.lua"), module_src("ai-blueprints.lua"))


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(child) for key, child in value.items()})
    if isinstance(value, list):
        return LUA.table_from([to_lua(child) for child in value])
    return value


def checked(bp):
    ok, faults = hall_check.blueprint.check_format({**bp, "tall_hall": False})
    assert ok, faults
    faults = hall_check.check(bp)
    reported = BP.hall_reasons(to_lua(bp))
    fields = ("code", "level", "x", "y", "words")
    assert faults == [{name: reported[i][name] for name in fields} for i in range(1, len(reported) + 1)]
    active = bp.get("tall_hall") is True
    want = faults if active else []
    assert hall_check.blueprint.check_format(bp) == (not want, want)
    lua_ok, lua_faults = BP.check_format(to_lua(bp))
    assert lua_ok == (not want)
    assert want == [{name: lua_faults[i][name] for name in fields} for i in range(1, len(lua_faults) + 1)]
    return [(fault["code"], fault["level"], fault["x"], fault["y"]) for fault in faults]


def hall():
    return {"v": 1, "ground": "rock", "tall_hall": True, "finish": {"smooth": 2},
            "legend": {"s": "Statue"}, "levels": [
                {"grid": ["###@###", "#s....#", "#.OOO.#", "#.O*O.#", "#.OOO.#", "#..>..#", "#######"]},
                {"grid": ["#######", "#.....#", "#.....#", "#.,,,.#", "#.....#", "#..<..#", "#######"]},
            ]}


@test("the lower dig remains held until the actual upper walls are finished")
def _():
    import test_x_e1 as fort

    fort._reset()
    site = fort.rock_site(7, 7, 2)
    started = fort.B.build_landmark(fort.lt(hall()), "S1", fort.meta(), fort.lt(fort.NOW), False)
    assert started.ok, dict(started)
    assert {int(key.rsplit(",", 1)[-1]) for key, tile in fort.W.tiles.items() if tile.designated} == {site.z}
    lower, upper = started.project_ids[2], started.project_ids[1]
    assert fort.B.load_projects().list[2].phase == "landmark_wait"
    assert not fort.B.furnish_project(lower, True).ok
    fort.dig_all()
    assert fort.B.furnish_project(upper, True).ok
    walls = [t for t in fort.W.tiles.values() if t.shape == "WALL" and t.smoothing]
    assert walls
    for tile in walls:
        tile.smoothed, tile.smoothing = True, False
    lost = walls[-1]
    lost.smoothed = False
    assert fort.report().stage == "tall_finish"
    assert fort.B.landmark_step(started.landmark_id, False).stage == "tall_finish"
    assert lost.smoothing
    lost.smoothed, lost.smoothing = True, False
    assert fort.report().stage == "tall_dig"
    dried = fort.B.landmark_step(started.landmark_id, True)
    assert dried.ok and dried.level == 2
    assert not any(tile.designated for tile in fort.W.tiles.values())
    step = fort.B.landmark_step(started.landmark_id, False)
    assert step.ok and step.level == 2
    assert {int(key.rsplit(",", 1)[-1]) for key, tile in fort.W.tiles.items() if tile.designated} == {site.z - 1}


def unfinished_hall(fort):
    fort._reset()
    site = fort.rock_site(7, 7, 2)
    started = fort.B.build_landmark(fort.lt(hall()), "S1", fort.meta(), fort.lt(fort.NOW), False)
    assert started.ok
    fort.dig_all()
    assert fort.B.furnish_project(started.project_ids[1], True).ok
    key = "ai-overseer/landmarks"
    walls = fort.W.persist[key].list[1].wall_finish[1]
    return site, started, walls


@test("wall blockers and an unread engraving list time out across reload without a lower dig")
def _():
    import test_x_e1 as fort

    clock, read = fort.B.now_tick, fort.B.tile_info
    try:
        for blocker in ("floor", "hidden", "marked", "unread", "engraving"):
            fort.B.now_tick, fort.B.tile_info = clock, read
            _, started, walls = unfinished_hall(fort)
            assert fort.B.finish_project(started.project_ids[1]).ok
            before = fort.B.slot_cap(fort.B.open_projects(fort.B.load_projects()))
            cell = walls.smooth[1]
            for tile in fort.W.tiles.values():
                if tile.smoothing:
                    tile.smoothing, tile.smoothed = False, True
            tile = fort.W.peek(cell.x, cell.y, walls.z)
            tile.smoothed = False
            if blocker == "floor":
                tile.shape = "FLOOR"
            elif blocker == "engraving":
                tile.smoothed = True
                walls.engrave[1] = fort.lt({"x": cell.x, "y": cell.y, "text": "e"})
            elif blocker == "unread":
                block = fort.LUA.eval("""function(read, c, z)
                    return function(x, y, zz)
                        if x == c.x and y == c.y and z == zz then return nil end
                        return read(x, y, zz)
                    end
                end""")
                fort.B.tile_info = block(read, cell, walls.z)
            else:
                tile[blocker] = True
            assert fort.report().stage == "levels", (blocker, dict(fort.report()))
            for key in ("ai-overseer/landmarks", "ai-overseer/projects"):
                fort.W.persist[key] = fort.lt(json.loads(json.dumps(fort.py(fort.W.persist[key]))))
            later = clock() + 113 * 1200
            fort.B.now_tick = fort.LUA.eval(f"function() return {later} end")
            report = fort.report()
            assert report.stage == "stalled" and report.standing and report.wall_stalled, (blocker, dict(report))
            assert "wall" in report.why, (blocker, dict(report))
            open_ = fort.B.open_projects(fort.B.load_projects())
            assert open_[1].phase == "landmark_wait" and fort.B.slot_cap(open_) == before + 1
            assert not fort.B.landmark_step(started.landmark_id, False).ok
            assert not any(t.designated for t in fort.W.tiles.values())
    finally:
        fort.B.now_tick, fort.B.tile_info = clock, read


@test("the ordinary building cap survives an unread tall hall record")
def _():
    import test_x_e1 as fort

    unfinished_hall(fort)
    open_ = fort.B.open_projects(fort.B.load_projects())
    assert any(p.phase == "landmark_wait" for p in fort.lua_list(open_))
    cap = fort.B.slot_cap(open_)
    read = fort.B.landmarks_data
    try:
        fort.B.landmarks_data = fort.LUA.eval("function() error('could not read the landmark record') end")
        assert fort.B.slot_cap(open_) == cap
    finally:
        fort.B.landmarks_data = read


@test("the smoothing cap leaves required wall jobs and still sets other jobs aside")
def _():
    import test_x_e1 as fort

    site, _, walls = unfinished_hall(fort)
    cell = walls.smooth[1]
    smooth = fort.LUA.execute("""
        local src, B, target, z = ...
        local memo = {}
        local U = {site_get = function(k, d) return memo[k] or d end,
                   site_put = function(k, d) memo[k] = d return true end}
        local env = setmetatable({reqscript = function(n)
            if n == 'ai-builder' then return B end
            if n == 'ai-util' then return U end
            error(n)
        end}, {__index = _G})
        assert(load(src, 'ai-feat-smooth', 't', env))()
        env.GAME.jobs = function()
            return {{id = 1, job = 1, x = target.x, y = target.y, z = z, k = 's'},
                    {id = 2, job = 2, x = 1, y = 1, z = z, k = 's'}}
        end
        env.GAME.drop = function(id) env.dropped = id return true end
        env.GAME.unmark = function() end
        return env
    """, (fort.LUA_DIR / "ai-feat-smooth.lua").read_text(encoding="utf-8"), fort.B, cell, site.z)
    result = smooth.smooth_tidy(fort.lt({"cap": 1, "worth": False}))
    assert result.ok and result.over == 1 and smooth.dropped == 2, (dict(result), smooth.dropped)


def bridge(length, pillar=False, width=1):
    deck = "." * width
    wall = "#" * (10 + width)
    bank = "#...." + "#" + "." * (width - 1) + "....#"
    floor = "#" + "." * (8 + width) + "#"
    top = ["#####@" + "#" * (4 + width), "#s" + "." * (7 + width) + "#", "#.OOO" + deck + "OOO.#"]
    top.extend(["#.O*O" + deck + "O*O.#"] * length)
    top.extend(["#.OOO" + deck + "OOO.#", "#....>" + "." * (3 + width) + "#", wall])
    base = [wall, floor, bank]
    base.extend([floor] * length)
    if pillar:
        base[2 + length // 2] = bank
    base.extend([bank, "#.,,.<" + "." * (3 + width) + "#", wall])
    bp = hall()
    bp["levels"] = [{"grid": top}, {"grid": base}]
    return bp


@test("railed hall with a used gallery and a single valued floor passes both checkers")
def _():
    assert checked(hall()) == []


@test("engraving an additional floor names its first tile")
def _():
    bp = hall()
    bp["levels"][0]["grid"][1] = "#s,..,#"
    assert checked(bp) == [("VALUE", 1, 2, 1)]


@test("a zone on the gallery adds a valued floor")
def _():
    bp = hall()
    bp["zone"] = {"kind": "dining", "level": 1}
    assert checked(bp) == [("VALUE", 1, None, None)]


@test("an omitted or null zone level means level one")
def _():
    bp = hall()
    bp["zone"] = {"kind": "dining"}
    assert checked(bp) == [("VALUE", 1, None, None)]
    bp["zone"]["level"] = None
    assert checked(bp) == [("VALUE", 1, None, None)]


@test("the hall's bottom floor must be valued")
def _():
    bp = hall()
    bp["levels"][1]["grid"][3] = "#.....#"
    assert checked(bp) == [("VALUE", 2, None, None)]


@test("finishing floors alone does not finish upper walls")
def _():
    bp = hall()
    bp["finish"]["smooth"] = 1
    assert checked(bp) == [("FINISH", 1, None, None)]


@test("an unused gallery and a ramp in place of its stair both name the gallery")
def _():
    bp = hall()
    bp["levels"][0]["grid"][1] = "#.....#"
    bp["levels"][0]["grid"][5] = "#.....#"
    bp["levels"][1]["grid"][5] = "#..^..#"
    assert checked(bp) == [("GALLERY", 1, 1, 1), ("GALLERY", 1, 1, 1)]


@test("a span of five unsupported tiles passes; the sixth needs a pillar")
def _():
    assert checked(bridge(5)) == []
    assert checked(bridge(6)) == [("SPAN", 1, 5, 8)]
    assert checked(bridge(6, pillar=True)) == []


@test("a span wider than one tile is still checked for missing pillars")
def _():
    assert checked(bridge(6, width=2)) == [("SPAN", 1, 5, 8), ("SPAN", 1, 6, 8)]
    assert checked(bridge(6, pillar=True, width=2)) == []


@test("rock below a planned rail can hold the far end of a span")
def _():
    bp = bridge(3)
    bp["levels"][0]["grid"][-3] = "#.OOOOOOO.#"
    assert checked(bp) == []


@test("a rock span can end at a solid bank")
def _():
    bp = bridge(3)
    bp["levels"][0]["grid"][2] = "#.OOO#OOO.#"
    assert checked(bp) == []


@test("the CLI and library use the same hall purpose for numbered variants")
def _():
    bp = hall()
    bp.pop("tall_hall")
    bp["levels"][0]["grid"] = [row.replace("O", ".").replace("*", ".") for row in bp["levels"][0]["grid"]]
    with TemporaryDirectory() as folder:
        path = Path(folder) / "great_hall_2.json"
        path.write_text(json.dumps(bp), encoding="utf-8")
        with patch.object(sys, "argv", ["hall_check", str(path)]), redirect_stdout(StringIO()) as output:
            assert hall_check.main() == 1, output.getvalue()
        assert "GALLERY" in output.getvalue()


@test("the hall checker keeps the existing rail, size, level and dig checks")
def _():
    for suffix, code in (("rail_missing", "RAIL"), ("too_wide", "SIZE"), ("six_levels", "SIZE"),
                         ("too_much_digging", "LIMIT")):
        path = ROOT / "tests" / "fixtures" / "blueprints" / f"bad_{suffix}.json"
        bp = json.loads(path.read_text(encoding="utf-8"))
        ok, faults = hall_check.blueprint.check_format(bp)
        assert not ok and faults[0]["code"] == code, faults[:1]


@test("audit the legacy chronicle with exact tile diagnostics")
def _():
    path = hall_check.blueprint.LIBRARY_DIR / "chronicle_hall.json"
    bp = json.loads(path.read_text(encoding="utf-8"))
    assert checked(bp) == [("VALUE", 1, 1, 1), ("GALLERY", 1, 1, 1)]


@test("fresh bridge admission refuses an unmarked chronicle and preserves a begun copy")
def _():
    import test_x_e1 as fort

    fort._reset()
    bp = fort.LIB["chronicle_hall"]
    fort.rock_site(21, 15, 2)
    started = fort.B.build_landmark(fort.lt(bp), "S1", fort.meta(purpose="chronicle_hall"), fort.lt(fort.NOW), False)
    assert started.ok
    key = "ai-overseer/landmarks"
    fort.W.persist[key] = fort.lt(json.loads(json.dumps(fort.py(fort.W.persist[key]))))
    fort.rock_site(21, 15, 2)
    result = fort.design_bridge().act_build_blueprint(fort.lt({"bp": bp, "site": "S1", "name": bp["name"],
                                                  "purpose": "chronicle_hall", "by": "library", "cap": 2500}))
    assert not result.ok and result.reasons[1].code == "VALUE", dict(result)
    report = fort.report()
    assert report.id == started.landmark_id and report.status == "building"


@test("the Python planner's fresh library keeps the compliant chronicle variant")
def _():
    import planner_design

    bp = hall()
    bp.pop("tall_hall")
    legacy = hall_check.blueprint.LIBRARY_DIR / "chronicle_hall.json"
    with TemporaryDirectory() as folder:
        library = Path(folder)
        (library / legacy.name).write_bytes(legacy.read_bytes())
        (library / "chronicle_hall_2.json").write_text(json.dumps(bp), encoding="utf-8")
        with patch.object(hall_check.blueprint, "LIBRARY_DIR", library), patch.object(planner_design, "_LIBRARY", None):
            assert set(planner_design._variants("chronicle_hall")) == {"chronicle_hall_2"}


@test("fresh admission stages a compliant unmarked atrium and refuses an unmarked hall with no gallery")
def _():
    import test_x_e1 as fort

    fort._reset()
    site = fort.rock_site(7, 7, 2)
    bp = hall()
    bp.pop("tall_hall")
    no_gallery = {**bp, "levels": [
        {"grid": [row.replace("O", ".").replace("*", ".") for row in bp["levels"][0]["grid"]]},
        bp["levels"][1],
    ]}
    action = {"bp": no_gallery, "site": "S1", "name": "The Hall", "purpose": "great_hall", "by": "ai", "cap": 2500}
    result = fort.design_bridge().act_build_blueprint(fort.lt(action))
    assert not result.ok and result.reasons[1].code == "GALLERY", dict(result)
    started = fort.design_bridge().act_build_blueprint(fort.lt(dict(action, bp=bp, purpose="descent")))
    assert started.ok, dict(started)
    assert {int(key.rsplit(",", 1)[-1]) for key, tile in fort.W.tiles.items() if tile.designated} == {site.z}


@test("late walls keep the slot lent")
def _():
    import test_x_e1 as fort

    _, started, walls = unfinished_hall(fort)
    assert fort.B.finish_project(started.project_ids[1]).ok
    lid = started.landmark_id
    held = fort.LUA.table()
    held[lid] = True
    cell = walls.smooth[1]
    fort.W.peek(cell.x, cell.y, walls.z).smoothed = False

    clock = fort.B.now_tick
    try:
        assert fort.B.tall_wall_stalls(held)[lid] is None
        later = clock() + 113 * 1200
        fort.B.now_tick = fort.LUA.eval(f"function() return {later} end")
        assert fort.report().stage == "stalled"
        assert fort.B.tall_wall_stalls(held)[lid] is True

        for cell in fort.lua_list(walls.smooth):
            tile = fort.W.peek(cell.x, cell.y, walls.z)
            tile.smoothed, tile.smoothing = True, False

        assert fort.report().stage == "tall_dig"
        # Without the late-wall mend, the loan ends while the lower dig still waits.
        assert fort.B.tall_wall_stalls(held)[lid] is True
    finally:
        fort.B.now_tick = clock


@test("resuming the lower level resets the wall deadline")
def _():
    builder, lower = LUA.execute("""
        local src = ...
        local now = 113 * 1200
        local lower = {id = 2, phase = 'landmark_wait', started = 0}
        local projects = {list = {
            {id = 1, phase = 'furnish', furnish_started = 0},
            lower,
        }}
        local landmarks = {list = {{
            landmark_id = 1, ground = 'rock', status = 'building', stage = 'levels',
            project_ids = {1, 2},
            wall_finish = {{z = 10, smooth = {{x = 1, y = 1}}, engrave = {}}},
        }}}
        local env = setmetatable({
            LANDMARKS_PART_LOCALS = {},
            load_projects = function() return projects end,
            landmarks_data = function() return landmarks end,
            now_tick = function() return now end,
            tick_of = function(date) return date end,
            tile_info = function() return {shape = 'WALL', smoothing = true} end,
        }, {__index = _G})
        assert(load(src, 'ai-builder-landmarks-stages', 't', env))()
        return env, lower
    """, module_src("ai-builder-landmarks-stages.lua"))

    assert builder.landmarks_report().list[1].stage == "stalled"
    lower.resumed, lower.started = True, builder.now_tick()
    report = builder.landmarks_report().list[1]
    # Without the resume mend, the old furnish date still makes the report stalled.
    assert report.status == "building" and report.stage == "levels"


@test("waiting openings get a weekly step")
def _():
    from types import SimpleNamespace

    import planner_design

    lid = 42
    memory = SimpleNamespace(culture={})
    planner_design.landmarks_of(memory, create=True)["list"].append({
        "id": 1, "landmark_id": lid, "name": "The Hall", "status": "building",
        "env": [7, 7, 2, "rock"],
    })
    state = {"landmarks": {"list": [
        {"id": lid, "ground": "rock", "status": "building", "stage": "opening"},
    ]}}

    def actions_at(tick):
        proposals = []
        planner_design.run_landmarks(state, {}, {}, proposals, [], memory, "architect", tick)
        return [proposal.action for proposal in proposals]

    day = planner_design.TICKS_PER_DAY
    now = 10 * day
    expected = [{"type": "landmark_step", "landmark_id": lid}]
    # Without the opening watch mend, a hall that only waits never gets a step, so its wait limit never runs.
    assert actions_at(now) == [] and actions_at(now + day) == []
    assert actions_at(now + 7 * day) == expected
    assert actions_at(now + 8 * day) == [] and actions_at(now + 14 * day) == expected


finish()
