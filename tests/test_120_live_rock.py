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


@test("switching live rock off uses the old channel action")
def _():
    x, y, z = ready_cut()
    fort.B.site_put(fort.B.STAGES_KEY, fort.lt({"live_rock_off": True}))
    fort.W.set(x + 1, y, z, fort.lt({"aquifer": True}))
    result = fort.B.landmark_step(1, False)
    assert result.ok and result.cut == 1 and fort.W.peek(x, y, z).designated, dict(result)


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


if __name__ == "__main__":
    finish()
