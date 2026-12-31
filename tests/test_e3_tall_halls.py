"""Build each of the three library tall halls on the fake fort's rock."""

import json
from unittest.mock import patch

import test_x_e1 as fort
from harness import make_test, finish
import planner_design


test = make_test(before=fort._reset)
DRAWINGS = (
    ("great_hall", 40, 2, 31, 28),
    ("god_hall", 60, 2, 18, 32),
    ("chronicle_hall", 80, 3, 50, 48),
)
def dig_levels(top, levels):
    marked = {int(key.rsplit(",", 1)[-1]) for key, tile in fort.W.tiles.items() if tile.designated}
    return marked & set(range(top - levels + 1, top + 1))


def furnish(pid):
    result = fort.B.furnish_project(pid, True)
    assert result.ok, dict(result)
    result = fort.B.finish_project(pid)
    assert result.ok, dict(result)
    return result.phase


def smooth(tiles):
    for tile in tiles:
        tile.smoothing, tile.smoothed = False, True


def reload_saved(landmark_id, *, drop_drawing=False):
    """Round-trip the saved records while leaving map tiles and jobs in place."""
    key = "ai-overseer/landmarks"
    landmarks = json.loads(json.dumps(fort.py(fort.W.persist[key])))
    saved = next(row for row in landmarks["list"] if row["landmark_id"] == landmark_id)
    if drop_drawing:
        saved.pop("drawing", None)
    fort.W.persist[key] = fort.lt(landmarks)
    key = "ai-overseer/projects"
    projects = json.loads(json.dumps(fort.py(fort.W.persist[key])))
    fort.W.persist[key] = fort.lt(projects)
    report = fort.report()
    assert report.id == landmark_id and report.drawing == saved.get("drawing")
    assert fort.lua_list(report.project_ids) == saved["project_ids"]
    return saved, {p["id"]: p["phase"] for p in projects["list"]}


def cut_and_build(kind, wonder, levels, cuts, rails, *, reload_pending=False, lose_wave=False):
    library = fort.blueprint.load_library_variants()
    drawing = kind + "_2"
    bp = library[kind][drawing]
    assert bp["likes"] == {"wonder": wonder}
    w, h, height, ground = fort.blueprint.env_of(bp)
    assert height == levels
    env = {"w": w, "h": h, "levels": height, "ground": ground}
    api = fort.design_bridge()
    offered = api.act_blueprint_sites(fort.lt({"env": env, "purpose": kind, "n": 4}))
    assert offered.ok, dict(offered)
    sites = [dict(s) for s in fort.lua_list(offered.sites)]
    entry = {"kind": kind, "by": "library"}
    traits = {"wonder": wonder, "verticality": 20}
    with patch.object(planner_design, "_LIBRARY", library):
        assert planner_design._library_choice(entry, traits, 42, sites) == drawing
        assert planner_design._library_choice(entry, dict(traits, wonder=wonder - 1), 42, sites) != drawing
        assert planner_design._library_choice(entry, dict(traits, verticality=19), 42, sites) != drawing
    site_id = sites[0]["id"]
    site = fort.B.offered_site(site_id)
    if isinstance(site, tuple):
        site = site[0]
    meta = {"bp": bp, "site": site_id, "name": bp["name"], "purpose": kind,
            "by": "library", "drawing": drawing, "cap": 2500}
    result = api.act_build_blueprint(fort.lt(meta))
    assert result.ok and result.drawing == drawing, dict(result)
    step = {"landmark_id": result.landmark_id}
    pids = fort.lua_list(result.project_ids)
    assert len(pids) == height
    assert dig_levels(site.z, height) == {site.z}, "the first dig marked a lower hall floor"
    assert fort.report().drawing == drawing
    _, phases = reload_saved(result.landmark_id)
    assert [phases[pid] for pid in pids] == ["dig", *(["landmark_wait"] * (height - 1))]

    fort.dig_all()
    top_phase = furnish(pids[0])
    all_smoothing = [tile for tile in fort.W.tiles.values() if tile.smoothing]
    walls = [tile for tile in all_smoothing if tile.shape == "WALL"]
    assert walls, "upper walls have no finishing jobs"
    last_wall = walls[-1]
    smooth(tile for tile in all_smoothing if tile is not last_wall)
    last_wall.smoothing, last_wall.smoothed = True, False
    if reload_pending:
        saved, phases = reload_saved(result.landmark_id, drop_drawing=True)
        assert saved["wall_finish"][0]["smooth"]
        assert [phases[pid] for pid in pids] == [top_phase, "landmark_wait", "landmark_wait"]
        api = fort.design_bridge()
    assert fort.report().stage != "tall_dig", "report offered a lower dig before the last wall was smooth"
    held = api.act_landmark_step(fort.lt(step))
    assert not held.ok and not dig_levels(site.z, height), dict(held)
    smooth([last_wall])
    if top_phase == "decorate":
        assert fort.B.engrave_project(pids[0]).ok

    next_level = 2
    cut_total, rail_total = 0, 0
    railed_levels = set()
    for _ in range(cuts + rails + height):
        reload_saved(result.landmark_id)
        report = fort.report()
        if report.status == "built":
            break
        action = api.act_landmark_step(fort.lt(step))
        assert action.ok, (dict(report), dict(action))
        if report.stage == "tall_dig":
            assert action.stage == "tall_dig" and action.level == next_level, dict(action)
            z = site.z - next_level + 1
            assert dig_levels(site.z, height) == {z}
            _, phases = reload_saved(result.landmark_id)
            assert phases[pids[next_level - 1]] == "dig"
            fort.dig_all()
            pid = pids[next_level - 1]
            phase = furnish(pid)
            smooth(tile for tile in fort.W.tiles.values() if tile.smoothing)
            if phase == "decorate":
                assert fort.B.engrave_project(pid).ok
            next_level += 1
            continue
        assert report.stage == "open", dict(report)
        cut_total += action.cut or 0
        rail_total += action.railed or 0
        levels_run = fort.lua_list(action.levels)
        for level in levels_run:
            if level.wave and level.level > 1:
                assert level.level - 1 in railed_levels, "the lower opening was cut before the upper rails stood"
        if lose_wave and any(level.wave and level.wave > 1 for level in levels_run):
            key = "ai-overseer/landmarks"
            record = fort.py(fort.W.persist[key])
            opening = record["list"][0]["open"][0]
            lost, *others = opening["waves"][opening["wave"] - 1]
            assert others
            fort.W.set(lost["x"], lost["y"], opening["z"], fort.lt({"designated": False}))
            fort.dig_all()
            opening["gave_up"] = opening["wave"]
            fort.W.persist[key] = fort.lt(json.loads(json.dumps(record)))
            assert fort.report().stage == "open", dict(fort.report())
            rail = api.act_landmark_step(fort.lt(step))
            assert rail.ok and rail.railed == rails and rail.cut == 0, dict(rail)
            pending = fort.lua_list(fort.W.placed)
            cells = [c for c in pending if c.mode == "build" and c.text == "CF"]
            assert len(cells) == rails
            for cell in cells:
                fort.W.set(cell.x, cell.y, cell.z, fort.lt({"building": True}))
            assert fort.report().stage == "opening"
            last, *rest = cells
            for cell in rest:
                fort.W.set(cell.x, cell.y, cell.z, fort.lt({"shape": "FORTIFICATION", "building": False}))
            fort.W.set(last.x, last.y, last.z, fort.lt({"building": False}))
            redo = api.act_landmark_step(fort.lt(step))
            assert redo.ok and redo.railed == 1 and redo.cut == 0, dict(redo)
            fort.W.set(last.x, last.y, last.z, fort.lt({"shape": "FORTIFICATION"}))
            report = fort.report()
            assert report.stage == "stalled" and report.status == "building" and report.why, dict(report)
            assert fort.W.peek(lost["x"], lost["y"], opening["z"]).shape == "FLOOR"
            return
        reload_saved(result.landmark_id)
        fort.dig_all()
        for level in levels_run:
            if not level.rails:
                continue
            z = site.z - level.level + 1
            cells = [c for c in fort.lua_list(fort.W.placed) if c.mode == "build" and c.text == "CF" and c.z == z]
            assert len(cells) == level.rails
            for cell in cells:
                fort.W.set(cell.x, cell.y, z, fort.lt({"building": True}))
            if level.level < height - 1:
                if reload_pending:
                    saved, phases = reload_saved(result.landmark_id, drop_drawing=True)
                    upper, lower = saved["open"]
                    assert upper["railed"] and lower["wave"] == 0
                    assert phases[pids[2]] == "landmark_wait"
                    api = fort.design_bridge()
                assert fort.report().stage == "opening"
                pending = api.act_landmark_step(fort.lt(step))
                assert pending.waiting and not pending.cut, dict(pending)
                assert not dig_levels(site.z, height)
            for cell in cells:
                fort.W.set(cell.x, cell.y, z, fort.lt({"shape": "FORTIFICATION", "building": False}))
            railed_levels.add(level.level)

    report = fort.report()
    assert report.status == "built" and report.id == result.landmark_id, dict(report)
    if reload_pending:
        assert report.drawing is None
    assert next_level == height + 1
    assert (cut_total, rail_total) == (cuts, rails)
    zones = [cell for cell in fort.lua_list(fort.W.placed) if cell.mode == "zone"]
    assert zones and {cell.z for cell in zones} == {site.z - height + 1}
    furniture = [cell for cell in fort.lua_list(fort.W.placed) if cell.mode == "build" and cell.text != "CF"]
    assert {cell.z for cell in furniture} == set(range(site.z - height + 1, site.z + 1))
    for level, layout in enumerate(bp["levels"], 1):
        for y, row in enumerate(layout["grid"]):
            for x, symbol in enumerate(row):
                if symbol in "*O":
                    tile = fort.W.peek(*fort.map_xy(site, bp, x, y, level))
                    assert tile.shape == {"*": "EMPTY", "O": "FORTIFICATION"}[symbol], (level, x, y)
    if kind == "god_hall":
        for y in range(6, 9):
            assert fort.W.peek(*fort.map_xy(site, bp, 7, y)).shape == "FLOOR"
        for y in (5, 9):
            assert fort.W.peek(*fort.map_xy(site, bp, 7, y, 2)).shape == "WALL"


@test("the oval dining hall finishes from top to bottom, with its gallery seated and railed")
def _():
    cut_and_build(*DRAWINGS[0])


@test("the bridge temple finishes from top to bottom and rails the crossing")
def _():
    cut_and_build(*DRAWINGS[1])


@test("the memorial resumes without a drawing ID and respects both wall and rail waits")
def _():
    cut_and_build(*DRAWINGS[2], reload_pending=True)


@test("after reload a lost cut wave finishes and retries its rails before reporting stalled")
def _():
    cut_and_build(*DRAWINGS[0], lose_wave=True)


@test("a cancelled tall hall resumes the middle stair and keeps its bottom level held")
def _():
    bp = fort.LIB["chronicle_hall_2"]
    w, h, height, _ = fort.blueprint.env_of(bp)
    site = fort.rock_site(w, h, height)
    r = fort.B.build_landmark(fort.lt(bp), "S1", fort.meta(), fort.lt(fort.NOW), False)
    assert r.ok, dict(r)
    pids = fort.lua_list(r.project_ids)
    fort.dig_all()
    furnish(pids[0])
    smooth(t for t in fort.W.tiles.values() if t.smoothing)
    assert fort.B.landmark_step(r.landmark_id, False).ok
    assert fort.B.cancel_project(pids[1]).ok
    _, phases = reload_saved(r.landmark_id, drop_drawing=True)
    assert [phases[pid] for pid in pids[1:]] == ["cancelled", "cancelled"]
    showpieces = fort.LUA.execute("""
        local src, B = ...
        local env = setmetatable({reqscript = function(name)
            if name == 'ai-builder' then return B end
            if name == 'ai-util' then return {site_put = B.site_put} end
            error(name)
        end}, {__index = _G})
        assert(load(src, 'ai-feat-showpieces', 't', env))()
        return env
    """, (fort.LUA_DIR / "ai-feat-showpieces.lua").read_text(encoding="utf-8"), fort.B)
    args = {"landmark_id": r.landmark_id}
    assert showpieces.resume(fort.lt(dict(args, dry_run=True))).ok
    assert not dig_levels(site.z, height)
    resumed = showpieces.resume(fort.lt(args))
    assert resumed.ok and not resumed.failed and not resumed.warning, dict(resumed)
    _, phases = reload_saved(r.landmark_id, drop_drawing=True)
    assert fort.report().status == "building"
    assert [phases[pid] for pid in pids[1:]] == ["dig", "landmark_wait"]
    assert dig_levels(site.z, height) == {site.z - 1}
    assert any(t.designated and str(t.dig_text).startswith("i") for t in fort.W.tiles.values())
    fort.dig_all()
    furnish(pids[1])
    smooth(t for t in fort.W.tiles.values() if t.smoothing)
    assert fort.report().stage == "open" and not dig_levels(site.z, height)


if __name__ == "__main__":
    finish()
