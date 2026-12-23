"""(0.108 review) DF's speed cap raised, against what the game's own side counts.

  * the cavern wells' shaft watcher held a shut well for 180 REAL seconds: at 300 ticks a
    second that is 45 game days without water for a troll that passed by;
  * the cavern recall, the weather's keep-in and an armed Drop lapse when the brain has not
    renewed them for 1-3 game days: 4-12 real seconds at a raised cap, about one cycle.

    python tests/test_108_unattended.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

import game_speed as gs  # noqa: E402
from test_106_fps import CALM, Bridge, drive  # noqa: E402
from test_fix148_wells import _watch  # noqa: E402

LEASES = ({"threats": {**CALM["threats"], "cavern_recall": {"on": True, "members": 4}}},
          {"society": {"weather_keep_in": {"members": 31}}},
          {"drop": {"state": "armed"}}, {"drop": {"state": "fired"}})


@test("a well shut for a lesser danger: as long in game time at a raised cap as at DF's own")
def _():
    need_lua()
    for tps, held, free in ((50, 170, 180), (100, 170, 180), (300, 50, 60), (1000, 17, 18)):
        _lua, env = _watch()
        sg = env.DATA.list[1].shaft_gate
        now, wall = env.NOW, env.WALL
        env.NOW, env.WALL = now + held * tps, wall + held
        env.CB()
        assert env.shaft_hold(3, sg) > 0 and env.HATCH.closed, (tps, "opened too soon")
        env.NOW, env.WALL = now + free * tps, wall + free
        env.CB()
        assert not env.HATCH.closed, (tps, "still shut")


@test("danger: a recall from the caverns, the weather's keep-in, an armed Drop; none of them, or let go: calm")
def _():
    for over in LEASES:
        assert gs.danger({**CALM, **over}), over
    for over in ({"threats": {**CALM["threats"], "cavern_recall": {"on": False}}},
                 {"society": {"weather_keep_in": {"members": 0}}}, {"drop": {"state": "ready"}}, {"drop": {}}):
        assert gs.danger({**CALM, **over}) == "", over


@test("governor: the cap comes down for them at the next report, and goes up again after calm")
def _():
    for over in LEASES[:3]:
        gs.reset()
        b = Bridge()
        g = gs.Governor(say=lambda x: None, cap=1000)
        now, tick = drive(g, b, 10, 0.0, 0)
        assert b.cap == 1000
        now, tick = drive(g, b, 1, now, tick, 2.0, **over)
        assert b.cap == 100, over
        now, tick = drive(g, b, 10, now, tick, 12.0, **over)
        assert b.cap == 100, over
        drive(g, b, 10, now, tick)
        assert b.cap == 1000


if __name__ == "__main__":
    finish()
