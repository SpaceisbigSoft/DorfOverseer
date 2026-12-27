"""(0.118p) The depot's sheet: a place already known waits for it too, and nothing is clicked without it.

    python tests/test_118p_sheet.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_118d_years3_sheet as S  # noqa: E402

H = S.H


def opened(**paint):
    lua, env, B = H.depot_env(**paint)
    S.map_only(lua, env)
    assert env.open_screen(False, None).clicking
    return lua, env, B, S.run_last(lua)


@test("the guessed place on a sheet not drawn yet: no miss counted, looked at again, then clicked as the guess it is")
def _():
    lua, env, B, step = opened(tx=44, ty=15)
    assert step(env) == 1 and env.LAST_OPEN is None
    f = B.read_file()
    assert not (f.misses[H.KEY] and f.misses[H.KEY].Depot), "a miss before the sheet was there"
    H.paint_sheet(lua, env, button=False)
    H.R47.paint(lua, env, 42, 15, "Trade")
    step(env)
    assert env.LAST_OPEN.how == "guess" and env.LAST_OPEN.opened, dict(env.LAST_OPEN)


@test("the sheet shut twice: given up at once, nothing clicked")
def _():
    lua, env, B, step = opened()
    vs = env.df["global"].game.main_interface.view_sheets
    vs.open = False
    assert step(env) == 1 and vs.open is True
    vs.open = False
    assert step(env) == 0 and vs.open is False and env.LAST_OPEN.shut and env.LAST_OPEN.tries == 1
    assert len(H.lst(env.CLICKS)) == 0


@test("another kind of sheet with the depot's number: the player's, left alone")
def _():
    lua, env, B, step = opened()
    H.paint_sheet(lua, env)
    vs = env.df["global"].game.main_interface.view_sheets
    vs.active_sheet = 999
    assert step(env) == 0 and vs.open is True and vs.active_sheet == 999
    assert len(H.lst(env.CLICKS)) == 0 and not env.LAST_OPEN.clicked


if __name__ == "__main__":
    finish()
