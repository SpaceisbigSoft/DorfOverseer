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


if __name__ == "__main__":
    finish()
