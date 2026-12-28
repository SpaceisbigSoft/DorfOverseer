"""(0.119 cross-check, topic living) What waited for ever, or let go on an unread word.

1 The depot outside waited for a deal at the inside one with no end: if DF sends caravans to the older, two stood for good.
2 A meal was set on any pile's tile within a food pile's outer box, another pile's in the notch of an L-shaped one too.
3 An army's flying mounts were birds while the hidden enemies could not be read.
4 The keep-in that takes over from the birds' alarm was refused, and the alarm stayed down all the same.
5 A messenger was replaced for an old mission while he walked out for a new one.

    python tests/test_119_xliving_waits.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_ntrade_caravans as TC  # noqa: E402
    import test_119_nmeals_kitchen as MK  # noqa: E402
    import test_119_nalarm_days as AD  # noqa: E402
    import test_119_ntelling_words as TW  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
import planner_fliers as P  # noqa: E402
import planner_weather as WE  # noqa: E402
from planner_core import Memory  # noqa: E402

DAY = 1200


def back(lua, B, days):
    lua.eval("function(B, n) local d = B.deep_depot_data(); d.joined = d.joined - n * 1200; B.site_put(B.DEEP_DEPOT_KEY, d) end")(B, days)


@test("no caravan trades inside: after half a year the proof of the way is enough and the old depot goes; not while a caravan is about")
def _():
    lua, B, P_ = TC.proven()
    assert "traded" in TC.D.sec()["why"]
    back(lua, B, 160)
    assert TC.D.sec()["waiting"] and not TC.D.act()["ok"]
    back(lua, B, 8)
    TC.come(lua, P_)
    assert TC.D.sec()["waiting"] and not TC.D.act()["ok"] and len(P_.old.jobs) == 0
    TC.come(lua, P_, False)
    assert not TC.D.sec().get("waiting"), TC.D.sec()
    assert TC.D.act()["ok"] and len(P_.old.jobs) == 1


@test("a meal is set on a tile of the food pile itself, not on another pile's within its outer box")
def _():
    env, w, clear, m = MK.kitchen((1, 14, 170, {}), (2, 20, 40, {}))
    w.pile(8, 10, True)
    env.dfhack.buildings = env.dfhack.buildings or env.load("return {}")()
    env.dfhack.buildings.containsTile = env.load("return function(b, x, y) return x >= 10 and x <= b.x2 end")()
    r = clear(spoil=True)
    assert r.set_down == 1 and m[1].x == 10, (dict(r), m[1].x)


@test("mounts are strays only when the hidden enemies were read, and none is there")
def _():
    bird = {"id": 5, "animal": True, "flier": True, "invader": True, "layer": "upper_levels", "size": 160000}
    for foes, errors, want in (({"lurk": 0}, {}, True), ({"lurk": 0, "lurk_unread": True}, {}, False), ({}, {}, False),
                               ({"lurk": 0}, {"alarm_foes": "failed"}, False)):
        s = {"others_on_map": {"threats": [dict(bird)]}, "alarm_foes": foes, "_errors": errors}
        P._mark_mounts(s, AD.CFG)
        assert P.small_flier(s["others_on_map"]["threats"][0], AD.CFG) is want, (foes, errors)


@test("birds: the keep-in refused, the alarm has its own days for them again")
def _():
    def near(refused):
        m, out = Memory(), []
        m.ai_alert_raised = True
        for d in range(4):
            s = AD.Y.base(30)
            s["date"].update(year=260, tick=(100 + d) * DAY)
            s["near_gates"] = {"on": False, "radius": 25, "members": 0, "gates": 1, "far": [], "far_total": 0}
            s["others_on_map"]["threats"] = [{"id": 5, "name": "Giant Cave Swallow", "animal": True, "flier": True, "invader": True,
                                              "distance_to_nearest_dwarf": 10, "layer": "upper_levels", "size": 160000}]
            s["civ_alert"] = d <= 1
            P.note(s, m, AD.CFG)
            out.append(s["others_on_map"]["threats"][0]["flier_near"])
            if refused and d == 1:
                WE.note_keep_in(m, 260 * 336 * DAY + (100 + d) * DAY + 100, dict(WE.KEEP_IN), False)
                assert not P.keep_in(s, m, AD.CFG) or m.weather_alarm.get("keep_in_failed")
        return out
    assert near(False) == [True, False, False, False]
    assert near(True)[:3] == [True, False, True], near(True)


@test("a messenger with an old mission that never left keeps the post while a new one is young: he may be walking out")
def _():
    def swap(days):
        s = TW.monastery(300000)
        s["missions"]["controllers"].append({"id": 7, "goal": "DIPLOMACY", "site": "Bakerpaths", "since": {"year": 252, "tick": 300000 - days * DAY},
                                             "epp": 1, "departed": False, "waiting": [{"unit_id": 16971, "on_map": True}]})
        props = []
        TW.OS._office_swap_rule(s, TW.TN.CFG, props, [], Memory())
        return props
    assert not swap(3) and not swap(27)
    assert len(swap(29)) == 1


if __name__ == "__main__":
    finish()
