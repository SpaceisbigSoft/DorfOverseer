"""(0.118, scenes2) The hatches of the eighth game (scn 160143, 160515): the flier rose to the locked cover by itself, held there four
days, and whether it wanted up was never known. Each cover is opened in the end.

    python tests/test_118_scenes2_hatch.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402


def staged(cover, moves=True, sticks=False):
    """The scene on test_113's rock; GAME.open as the game does it: some ticks after it is asked; `sticks`: by its flag alone."""
    H = borrow("test_113_hatch_lids")
    w, r = H["scene"](cover)
    p, st = r.cover_at, {"asked": None, "asks": 0, "open": False}

    def open_(_id, _cover, ask=None, last=None):
        if ask:
            st["asks"] += 1
            st["asked"] = st["asked"] or w.t
            st["open"] = st["open"] or bool(sticks and last)
        if moves and not sticks and st["asked"] and w.t - st["asked"] >= 30:
            st["open"] = True
        return st["open"]
    w.game.open = open_
    w.game.put = lambda _i, q: (w.where(q.x, q.y, q.z), True)[1]
    return H, w, p, st


def play(w, p, ticks, comes=lambda s: False):
    """The eighth game: at the cover after 65 ticks, there it stays; it comes up when `comes` says so."""
    w.where(p.x + 2, p.y + 2, 14)
    for _ in range(ticks // 5):
        s = w.look(5)
        if comes(s):
            w.where(p.x, p.y, 20)
        elif w.t >= 65:
            w.where(p.x, p.y, 19)
        if s.passed_at:
            break
    return w.run.scene


@test("(lua) the eighth game's hatch: held four days, not lifted unlocked; a day later it stands open and the flier is up: a pass that says all three")
def _():
    need_lua()
    H, w, p, st = staged("hatch")
    s = play(w, p, 7 * 1200, comes=lambda s: s.opened_at and w.t - s.opened_at > 40)
    assert s.control_at == 4800 and 6000 <= s.opened_at <= 6040 and s.passed_at and s.under >= 4700 and not s.put, dict(s)
    got = H["judged"](w, "hatch", False, 5.1)
    assert got[0] == "pass" and "unlocked" in got[1][0] and "opened wide, the beast came up" in got[1][0], got


@test("(lua) up as soon as it is unlocked: judged by that, never opened. Not up by the open shaft either: void, and it says so")
def _():
    need_lua()
    H, w, p, st = staged("hatch")
    s = play(w, p, 7 * 1200, comes=lambda s: s.control_at)
    assert not s.opened_at and not st["asks"] and H["judged"](w, "hatch", False, 4.1)[0] == "pass"
    H, w, p, st = staged("hatch")
    s = play(w, p, 7 * 1200)
    got = H["judged"](w, "hatch", True, 7)
    assert s.opened_at and got[0] == "void" and "opened wide either" in got[1][0], got


@test("(lua) a grate, never opened until now: opened after four days, up it comes: a pass; broken before that: a fail as ever")
def _():
    need_lua()
    H, w, p, st = staged("grate")
    s = play(w, p, 7 * 1200, comes=lambda s: s.opened_at)
    assert 4800 <= s.opened_at <= 4840 and s.control_at == s.opened_at, dict(s)
    got = H["judged"](w, "hatch_grate", False, 4.2)
    assert got[0] == "pass" and "unlocked" not in got[1][0], got
    H, w, p, st = staged("grate")
    play(w, p, 2400)
    w.there = False
    w.look(5)
    assert H["judged"](w, "hatch_grate", False, 2.1)[0] == "fail" and not st["asks"]


@test("(lua) a hatch the game's own way does not move is opened by its flag at the third asking, 200 ticks apart; one that can't be opened: void")
def _():
    need_lua()
    H, w, p, st = staged("hatch", sticks=True)
    s = play(w, p, 7 * 1200)
    assert s.opened_at == 6000 + 400 and st["asks"] == 3, (dict(s), st)
    H, w, p, st = staged("grate", moves=False)
    s = play(w, p, 7 * 1200)
    assert not s.opened_at and not s.control_at and H["judged"](w, "hatch_grate", True, 7)[0] == "void"      # (it stood there by itself, as the eighth game's did)


if __name__ == "__main__":
    finish()
