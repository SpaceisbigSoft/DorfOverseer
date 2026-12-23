"""(0.105.152) The keeper's Stop opens gates only in the fort it can show is its
own: pinned, the same world and site, the same game folder; and the game gets
that identity to check again. The keeper stops whatever the answer.

    python tests/test_0105152_stop_target.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import dfhack  # noqa: E402
import keeper  # noqa: E402
import pin  # noqa: E402
import planner_way_out as pw  # noqa: E402

TMP = Path(tempfile.mkdtemp())
keeper.LOG_DIR = TMP
keeper.STOP_FILE = TMP / "keeper-stop"
keeper.LOG = TMP / "unattended.log"
keeper.STATUS = TMP / "status.txt"
keeper.HEARTBEAT = TMP / "heartbeat"
pin.PIN_FILE = TMP / "keeper-pin.json"
pin.LAST_FORT = TMP / "last-fort.json"
dfhack.CONFIG_PATH = TMP / "config.json"

GAME = "D:/DF-B"
PIN = {"world": "Omon Obin", "site": "0", "save_dir": "region4", "df_path": GAME}
SAME = object()


class Game:
    def __init__(self, fort=SAME, df_path=GAME, boom=False, reply=None):
        self.fort = {"world": "Omon Obin", "site_id": 0} if fort is SAME else fort
        self.df_path, self.boom, self.reply, self.acts = df_path, boom, reply, []
        self.version = None

    def handshake(self):
        self.version = {"df_path": self.df_path} if self.df_path else {}
        return self.version

    def status(self):
        return {"in_fort": True}

    def state(self, include_units=True, tier=None):
        if self.boom:
            raise OSError("no answer")
        return {"fort": self.fort}

    def act(self, a):
        self.acts.append(a)
        return dict(self.reply or {"ok": True, "opened": 2})


def setup(pinned=PIN, own="D:/DF-B/Dwarf Fortress.exe"):
    pin.PIN_FILE.unlink(missing_ok=True)
    if pinned:
        pin.PIN_FILE.write_text(json.dumps(pinned), encoding="utf-8")
    dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": own} if own else {}), encoding="utf-8")


def stop(game):
    """The keeper's own cleanup, in a process without DFAI_PIN (as the keeper's is)."""
    assert not os.environ.get("DFAI_PIN")
    said, real, keeper.log = [], keeper.log, None
    keeper.log, keeper.LEAVE_BRIDGE = said.append, lambda: game
    try:
        keeper.leave_fort_open()
    finally:
        keeper.log, keeper.LEAVE_BRIDGE = real, None
    return " ".join(said)


def withheld(game, words):
    text = stop(game)
    assert game.acts == [], game.acts
    assert words in text, text


@test("the keeper's own fort: the leave goes once, with its identity (site 0 is a site)")
def _():
    setup()
    g = Game(df_path="d:\\df-b\\")            # DF's spelling may differ
    assert "2 gate piece(s)" in stop(g)
    assert g.acts == [{"type": "way_out_leave", "expect": {"world": "Omon Obin", "site_id": 0, "df_path": GAME}}], g.acts


@test("no pin: nothing sent, said")
def _():
    setup(pinned=None)
    withheld(Game(), "no pinned fort")


@test("an empty pulse, or one without a site: nothing sent, said")
def _():
    setup()
    withheld(Game(fort={}), "did not say which fort")
    withheld(Game(fort={"world": "Omon Obin"}), "did not say which fort")


@test("another world: nothing sent, said")
def _():
    setup()
    withheld(Game(fort={"world": "Other", "site_id": 0}), "Pinned:")


@test("another site: nothing sent, said")
def _():
    setup()
    withheld(Game(fort={"world": "Omon Obin", "site_id": 7}), "Pinned:")


@test("another slot's game folder (same world and site): nothing sent, by config.json or by the pin alone")
def _():
    setup()
    withheld(Game(df_path="D:/DF-C"), "D:/DF-C")
    setup(own=None)
    withheld(Game(df_path="D:/DF-C"), "D:/DF-C")


@test("a game that doesn't name its folder: nothing sent when this side knows one; with none known, world and site decide")
def _():
    setup()
    withheld(Game(df_path=None), "which folder")
    setup(pinned={k: v for k, v in PIN.items() if k != "df_path"}, own=None)
    g = Game(df_path=None)
    stop(g)
    assert g.acts == [{"type": "way_out_leave", "expect": {"world": "Omon Obin", "site_id": 0}}], g.acts


@test("state() raising: nothing sent, never raised")
def _():
    setup()
    withheld(Game(boom=True), "failed")


@test("the overseer under the keeper sends the pin's identity; an unpinned manual run the plain action")
def _():
    setup()
    g = Game(boom=True)                      # no extra read
    os.environ["DFAI_PIN"] = "1"
    try:
        pw.leave_open(g, lambda s: None, check=False)
    finally:
        del os.environ["DFAI_PIN"]
    assert g.acts[0].get("expect") == {"world": "Omon Obin", "site_id": 0, "df_path": GAME}, g.acts
    g = Game()
    pw.leave_open(g, lambda s: None, check=False)
    assert g.acts == [{"type": "way_out_leave"}], g.acts
    assert pw.LEAVE_ACTION == {"type": "way_out_leave"}


@test("the game's own refusals are said plainly")
def _():
    setup()
    t = stop(Game(reply={"ok": False, "rejected": True, "wrong_fort": True, "error": "another fort is loaded"}))
    assert "not done: another fort is loaded" in t and "Nothing was changed" in t, t
    t = stop(Game(reply={"ok": False, "rejected": True, "unknown_danger": True, "error": "the dangers can't be read"}))
    assert "gates stay as they are: the dangers can't be read" in t, t


@test("an enemy in reach: the watcher's promise only where the entrances are mapped")
def _():
    for unmapped in (False, True):
        said = []
        g = Game(reply={"ok": False, "enemy": True, "error": "an enemy is in reach",
                        **({"unmapped": True} if unmapped else {})})
        pw.leave_open(g, said.append, check=False)
        line = " ".join(said)
        assert "stay as they are" in line, said
        assert ("watcher opens them itself" in line) is not unmapped, said


@test("keeper.main: Ctrl-C and the stop file both end it with 'Keeper stopped', cleanup withheld or not")
def _():
    for how in ("ctrl-c", "file"):
        for pinned in (True, False):
            setup()
            keeper.LOG.unlink(missing_ok=True)
            g = Game()

            class Proc:
                stdout = iter(())

                def poll(self):
                    # (main clears an old run's pin: this run's own is taken after it)
                    if pinned:
                        pin.PIN_FILE.write_text(json.dumps(PIN), encoding="utf-8")
                    if how == "ctrl-c":
                        raise KeyboardInterrupt
                    keeper.STOP_FILE.write_text("stop", encoding="utf-8")
                    return None

                def kill(self):
                    pass
            keeper.LEAVE_BRIDGE = lambda: g
            try:
                assert keeper.main([], popen=lambda *a, **k: Proc(), sleep=lambda s: None, max_runs=1) == 0
            finally:
                keeper.LEAVE_BRIDGE = None
            assert "Keeper stopped (" in keeper.LOG.read_text(encoding="utf-8")
            assert len(g.acts) == (1 if pinned else 0), (how, pinned, g.acts)


if __name__ == "__main__":
    finish()
