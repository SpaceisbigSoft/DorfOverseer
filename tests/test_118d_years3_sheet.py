"""(0.118d, years3) The depot's sheet read before it is on the screen: the Deep mine's elves of 27 Dec (scn-20261227141531-d4ad, 15:26 to 15:27)
were opened three times, the text read each time was the map's, and they left untraded with 65 goods at the depot.

    python tests/test_118d_years3_sheet.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_r2_h5 as H  # noqa: E402


def map_only(lua, env):
    """What the third try read: the top bar and the camera's caption."""
    H.R47.paint(lua, env, 60, 1, "Early Spring")
    H.R47.paint(lua, env, 60, 5, "A caravan arrives")
    H.R47.paint(lua, env, 60, 6, "following it to the depot")


def run_last(lua):
    return lua.eval("function(env) local n = #env.TIMERS; env.TIMERS[n](); return #env.TIMERS - n end")


def opened():
    lua, env, B = H.depot_env()
    H.retire(B)
    map_only(lua, env)
    assert env.open_screen(False, None).clicking
    return lua, env, run_last(lua)


@test("the sheet not drawn yet: looked at again, no try used up; drawn: the button is clicked")
def _():
    lua, env, step = opened()
    assert step(env) == 1 and env.LAST_OPEN is None, "looked at again, not given up"
    assert step(env) == 1 and env.can_open_now()
    H.paint_sheet(lua, env)
    step(env)
    lo = env.LAST_OPEN
    assert lo.how == "found" and lo.opened and lo.looks == 3, dict(lo)
    assert env.df["global"].game.main_interface.trade.open


@test("shut meanwhile: put up again once; never drawn: given up after OPEN_LOOKS looks, one try")
def _():
    lua, env, step = opened()
    vs = env.df["global"].game.main_interface.view_sheets
    vs.open = False
    assert step(env) == 1 and vs.open is True
    n = 1
    while step(env) == 1:
        n += 1
        assert n < 40
    lo = env.LAST_OPEN
    assert n + 1 == env.OPEN_LOOKS == lo.looks and lo.tries == 1 and lo.shut and not lo.clicked, dict(lo)
    assert vs.open is False and len(H.lst(env.CLICKS)) == 0


@test("the sheet is there and has no Trade button: said at once")
def _():
    lua, env, step = opened()
    H.paint_sheet(lua, env, button=False)
    assert step(env) == 0 and env.LAST_OPEN.search == "none" and env.LAST_OPEN.looks == 1, dict(env.LAST_OPEN)


if __name__ == "__main__":
    finish()
