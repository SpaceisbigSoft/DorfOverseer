"""(0.119) A backup put back while the game stands at its title screen is not in the list of saves it read as it started (the crash
drill of 28 Dec 2026, torn_save): the game is closed and started again for it, and the refusal is not counted against the save.

    python tests/test_119_relist.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
os.environ["DFAI_LOG_DIR"] = str(Path(tempfile.mkdtemp()) / "logs")

import revive  # noqa: E402
from dfhack import GameNotRunning  # noqa: E402

test = make_test()
NAME = "AI restore 2026-12-28 1954"
EMPTY = '{"error":"no save of the world W among ","ok":false}'            # word for word as in the drill


class Game:
    """A game that lists only the saves there were when it started."""
    def __init__(self, disk, blind=False):
        self.disk, self.blind, self.up, self.world = disk, blind, True, False
        self.listed, self.asked = list(disk), []

    def start(self, _cmd=None):
        self.up, self.world, self.listed = True, False, [] if self.blind else list(self.disk)

    def run(self, *args, timeout=None):
        if not self.up:
            raise GameNotRunning("down")
        if args[0] == "lua":
            return "WORLD-LOADED SITE=7" if self.world else "NO-WORLD SITE="
        if args[1] == "status":
            return "{}"
        self.asked.append(args[-1])
        for f in args[-1].split("|"):
            if f in self.listed:
                self.world = True
                return '{"ok":true,"folder":"%s"}' % f
        return EMPTY


def reviver(game, closes=True):
    logs, closed, t = [], [], [1000.0]
    rv = revive.Reviver(logs.append, dfhack=game, launcher=game.start, clock=lambda: t[0])
    rv.candidates = lambda: ([f for f in game.disk if f.startswith("AI restore")], "W")
    rv.any_df = lambda: True
    rv.df_running = lambda: False
    rv.can_ask = lambda: False
    rv.save_stamp = lambda f: 1.0

    def restore(_log):
        if NAME in game.disk:
            return None
        game.disk.append(NAME)
        return NAME

    def close(now, why, safe_mid_save=False):
        closed.append((now, why, safe_mid_save))
        rv.last_kill = now
        if closes:
            game.up = False
        else:
            rv.last_kill = now - revive.HUNG_KILL_EVERY_S + revive.REFUSED_AGAIN_S
        return closes
    rv.restore, rv.close_game = restore, close

    def play(minutes):
        for _ in range(minutes * 12):
            t[0] += 5
            rv.tick()
    return rv, logs, closed, play


@test("a restored save the title doesn't list: the game is started again, the save loads, no failed load is counted")
def _():
    old, revive.launch_command = revive.launch_command, lambda: "df.exe"
    try:
        game = Game(["autosave 1"])
        rv, logs, closed, play = reviver(game)
        rv.last_kill = 990.0                            # (closed a moment ago for something else: no hour's wait)
        play(10)
    finally:
        revive.launch_command = old
    assert game.world and len(closed) == 1 and closed[0][2] is True, (game.world, closed, logs)
    assert game.asked == [NAME, NAME] and rv.load_fails == {}, (game.asked, rv.load_fails)
    assert not any("is left to try" in x for x in logs), logs


@test("the same after the keeper itself was started anew (it doesn't know that it was a restored one)")
def _():
    old, revive.launch_command = revive.launch_command, lambda: "df.exe"
    try:
        game = Game(["autosave 1"])
        game.disk.append(NAME)
        rv, logs, closed, play = reviver(game)
        play(10)
    finally:
        revive.launch_command = old
    assert game.world and len(closed) == 1 and rv.load_fails == {}, (closed, rv.load_fails, logs)


@test("never listed, started again or not: closed once only, then counted as before and given up")
def _():
    old, revive.launch_command = revive.launch_command, lambda: "df.exe"
    try:
        game = Game(["autosave 1"], blind=True)
        rv, logs, closed, play = reviver(game)
        play(180)
    finally:
        revive.launch_command = old
    assert len(closed) == 1 and rv.load_fails == {NAME: revive.LOAD_FAILS_MAX}, (closed, rv.load_fails)
    assert any("is left to try" in x for x in logs), logs


@test("Windows refuses to close it: asked three times ten minutes apart, not every look, then counted as before")
def _():
    game = Game(["autosave 1"])
    rv, logs, closed, play = reviver(game, closes=False)
    play(180)
    assert len(closed) == revive.RELIST_TRIES, closed
    assert all(b[0] - a[0] >= revive.REFUSED_AGAIN_S for a, b in zip(closed, closed[1:])), closed
    assert rv.load_fails == {NAME: revive.LOAD_FAILS_MAX}, rv.load_fails


@test("a save found in another world, or twice, is not 'not listed'")
def _():
    say = '{"ok":false,"error":"no save of the world W among %s"}'
    assert revive.not_listed(EMPTY, NAME) and revive.not_listed(say % "autosave 1: Other", NAME)
    assert not revive.not_listed(say % f"{NAME}: Other", NAME)
    assert not revive.not_listed(say % f"{NAME}: two saves of that name (another game's too), skipped", NAME)
    assert revive.not_listed('{"error":"no save called %s on the title screen"}' % NAME, NAME)
    assert not revive.not_listed('{"error":"not at the title screen"}', NAME)


finish()
