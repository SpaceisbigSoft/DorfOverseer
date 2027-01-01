"""Fresh ground checks at the staged landmark action boundary."""

import test_x_e1 as fort
from harness import finish, make_test


test = make_test(before=fort._reset)


def ready_cut():
    blueprint = fort.FIX["good_atrium"]
    fort.rock_site(7, 7, 2)
    result = fort.B.build_landmark(fort.lt(blueprint), "S1", fort.meta(), fort.lt(fort.NOW), False)
    assert result.ok, dict(result)
    fort.dig_all()
    fort.furnish_levels(result)
    assert fort.report().stage == "open"
    opening = fort.B.landmarks_data().list[1].open[1]
    cell = opening.waves[1][1]
    return cell.x, cell.y, opening.z


@test("an aquifer exposed beside the ready wave holds dry and live calls")
def _():
    x, y, z = ready_cut()
    assert fort.B.landmark_step(1, True).ok
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    for dry in (True, False):
        result = fort.B.landmark_step(1, dry)
        assert result.waiting and not result.ok and "aquifer" in result.error, dict(result)
        assert not fort.W.peek(x, y, z).designated
        assert fort.B.landmarks_data().list[1].open[1].wave == 0
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": False}))
    result = fort.B.landmark_step(1, False)
    assert result.ok and result.cut == 1 and fort.W.peek(x, y, z).designated, dict(result)


@test("a new cavern exposure or a changed floor holds the wave")
def _():
    x, y, z = ready_cut()
    fort.W.set(x, y, z - 1, fort.lt({"shape": "EMPTY", "feature_global": True}))
    result = fort.B.landmark_step(1, False)
    assert result.waiting and not result.ok and "cavern" in result.error, dict(result)
    fort.W.set(x, y, z - 1, fort.lt({"shape": "FLOOR", "feature_global": False}))
    fort.W.set(x, y, z, fort.lt({"shape": "WALL"}))
    result = fort.B.landmark_step(1, False)
    assert result.waiting and not result.ok and "floor" in result.error, dict(result)
    assert not fort.W.peek(x, y, z).designated


@test("a protected route can hold a staged cut after the hall is dug")
def _():
    x, y, z = ready_cut()
    cells, refusal = fort.B.stage_cells, fort.B.stage_refusal
    fort.B.stage_cells = fort.LUA.eval("function(_, cells) return cells end")
    fort.B.stage_refusal = fort.LUA.eval("""function(kind, cells)
        assert(kind == 'landmark opening' and cells[1].text == 'h')
        return {stage = 'WAY', error = 'it would cut off the only way home'}
    end""")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.waiting and result.live_rock and "way home" in result.error, dict(result)
        assert not fort.W.peek(x, y, z).designated
    finally:
        fort.B.stage_cells, fort.B.stage_refusal = cells, refusal


@test("switching live rock off uses the old channel action")
def _():
    x, y, z = ready_cut()
    fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    result = fort.B.landmark_step(1, False)
    assert result.ok and result.cut == 1 and fort.W.peek(x, y, z).designated, dict(result)


@test("an unfinished opening search resumes on the short search retry")
def _():
    ready_cut()
    cells, refusal = fort.B.stage_cells, fort.B.stage_refusal
    fort.B.stage_cells = fort.LUA.eval("function(_, cells) return cells end")
    fort.B.stage_refusal = fort.LUA.eval("function() return {searching = true, error = 'looking for a safe route'} end")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.searching and not result.waiting and not result.live_rock, dict(result)
    finally:
        fort.B.stage_cells, fort.B.stage_refusal = cells, refusal
    assert fort.B.landmark_step(1, False).cut == 1


def ready_furniture(*, required=False, legacy=False):
    furniture = [{"x": 21, "y": 21, "text": "s"}, {"x": 21, "y": 23, "text": "s"}]
    floors = [{"z": 80, "walls": [], "floor": [], "furnish": furniture, "place": [], "zone": []}]
    if required:
        floors.append({"z": 81, "furnish": [], "place": [{"x": 20, "y": 20, "text": "f(2x2)"}], "zone": []})
    record = {"landmark_id": 1, "ground": "surface", "stage": "floor", "status": "building", "level": len(floors),
              "surface": floors}
    if legacy:
        floors[-1].update({"walls": [], "floor": []})
    else:
        record.update({"steps": [], "step": 0})
    fort.B.site_put("ai-overseer/landmarks", fort.lt({"next": 2, "list": [record]}))


@test("full-batch furnishing refusals hold the same stage in preview and in a live write")
def _():
    ready_furniture(required=True)
    old = fort.B.qf_try
    refuse = fort.LUA.eval("""function(old, mode_to_refuse) return function(mode, cells, z, x, y, dry, need)
        if mode == mode_to_refuse and dry and need then return false, 'dry' end
        return old(mode, cells, z, x, y, dry, need)
    end end""")
    try:
        for mode in ("build", "place"):
            fort.B.qf_try = refuse(old, mode)
            for dry in (True, False):
                result = fort.B.landmark_step(1, dry)
                assert not result.ok and result.waiting and result.live_rock and result.stage == "floor", dict(result)
                assert len(fort.W.placed) == 0
    finally:
        fort.B.qf_try = old


@test("a late wagon shoulder claim omits one statue and keeps the flank")
def _():
    ready_furniture()
    old = fort.B.wagon_way_at
    fort.B.wagon_way_at = fort.LUA.eval("function(x, y, z) return x == 21 and y == 21 and z == 80 end")
    try:
        dry = fort.B.landmark_step(1, True)
        assert dry.ok and dry.skipped == 1 and len(fort.W.placed) == 0, dict(dry)
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.skipped == 1 and result.placed == 1, dict(result)
        assert [(c.x, c.y) for c in fort.lua_list(fort.W.placed)] == [(21, 23)]
        assert len(fort.B.landmarks_data().list[1].surface[1].furnish) == 1
    finally:
        fort.B.wagon_way_at = old


@test("a required pile's far corner holds all phases of furnishing")
def _():
    ready_furniture(required=True, legacy=True)
    old = fort.B.wagon_way_at
    fort.B.wagon_way_at = fort.LUA.eval("function(x, y, z) return x == 21 and y == 21 and z == 81 end")
    try:
        result = fort.B.landmark_step(1, False)
        assert result.waiting and not result.ok and "wagon" in result.error, dict(result)
        assert len(fort.W.placed) == 0
        assert fort.B.landmarks_data().list[1].stage == "floor"
        fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.placed >= 3, dict(result)
    finally:
        fort.B.wagon_way_at = old


@test("furnishing rereads a wagon route changed outside the cached owner")
def _():
    ready_furniture()
    load = fort.LUA.eval("""function(src, builder)
        local env = setmetatable({reqscript = function() return builder end}, {__index = _G})
        assert(load(src, 'ai-wagon-way', 't', env))()
        return env
    end""")
    way = load((fort.LUA_DIR / "ai-wagon-way.lua").read_text(encoding="utf-8"), fort.B)
    old = fort.B.wagon_way_at
    replace = fort.LUA.eval("""function(way)
        local old = reqscript
        reqscript = function(name) if name == 'ai-wagon-way' then return way end return old(name) end
        return old
    end""")
    old_req = replace(way)
    fort.B.wagon_way_at = way.claimed
    try:
        assert not way.claimed(21, 21, 80)
        fort.B.site_put("ai-overseer/wagon_way", fort.lt({"path": [{"x": 20, "y": 21, "z": 80}]}))
        assert not way.claimed(21, 21, 80), "fixture should have an old cache"
        result = fort.B.landmark_step(1, False)
        assert result.ok and result.skipped == 1, dict(result)
        assert [(c.x, c.y) for c in fort.lua_list(fort.W.placed)] == [(21, 23)]
    finally:
        fort.B.wagon_way_at = old
        fort.LUA.globals().reqscript = old_req


if __name__ == "__main__":
    finish()
