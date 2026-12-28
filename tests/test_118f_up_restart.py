"""(0.118) The step of a real fort from 0.109.3: a planned restart never ends DF in the middle of its save, no other run's
restored save is loaded, a broken title script is told, the player's off switches survive a config.json caught half written,
and setup_check says when it could not look.

    python tests/test_118f_up_restart.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import fresh_start as fs  # noqa: E402
import switches_off  # noqa: E402

test = make_test()


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Rv:
    def __init__(self, *answers):
        self.answers = list(answers)

    def _dfhack(self):
        return self

    def run(self, *a):
        x = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(x, Exception):
            raise x
        return x


@test("a save whose files stand still while the game still writes is waited for; no answer is no yes")
def _():
    d = Path(tempfile.mkdtemp())
    (d / "world.sav").write_bytes(b"x")
    for p in (d / "world.sav", d):
        os.utime(p, (1002, 1002))
    newest = lambda: ("autosave 1", 1002.0, d)  # noqa: E731
    for busy in ("SAVING=true", dfhack.NoAnswer("busy"), "SAVING=?"):
        c, rv = Clock(), Rv(*[busy] * 20, "SAVING=false")
        assert fs.wait_saved(1000.0, clock=c, sleep=c.sleep, newest=newest, over=lambda: fs.save_over(rv)) == "autosave 1"
        assert c.t >= 1000 + 30 + 20 * 5, (busy, c.t)
        c = Clock()
        assert fs.wait_saved(1000.0, clock=c, sleep=c.sleep, newest=newest, over=lambda: fs.save_over(Rv(busy))) is None


@test("the keeper asks the game before it closes it")
def _():
    import keeper
    import night_guard
    got, was, on = {}, fs.wait_saved, night_guard.on
    f = type("F", (), {"put_off": lambda self, now, why: got.update(why=why), "busy": None, "publish_state": lambda self: None})()
    fs.wait_saved = lambda asked, **k: got.update(over=k["over"]()) or None
    keeper.EXTRAS.update(fresh=f, reviver=Rv("SAVING=true"))
    night_guard.on = lambda name: False
    try:
        assert keeper.do_fresh_start({"hours": 3.0, "how": "calm"}) is False
    finally:
        fs.wait_saved, night_guard.on = was, on
        keeper.EXTRAS.pop("fresh")
        keeper.EXTRAS["reviver"] = None
    assert got["over"] is False, got


@test("gates of which nothing can be told are not calm")
def _():
    import planner_gates_lockdown as g
    was = g.ai_gates_shut
    g.ai_gates_shut = lambda s, m: 1 / 0
    try:
        why, threat = fs.calm_verdict({}, None)
    finally:
        g.ai_gates_shut = was
    assert any("gates" in w for w in why) and not threat, why


@test("a save restored from another run's copy is no candidate; this run's and an unmarked one are")
def _():
    import backup
    import pin
    import revive
    d = Path(tempfile.mkdtemp())
    save, back = d / "df" / "save", d / "backups"
    for i, n in enumerate(("region4", "autosave 1", "AI restore 2026-12-01 0100", "AI restore 2026-12-02 0100", "AI restore 2026-12-03 0100")):
        (save / n).mkdir(parents=True)
        (save / n / "world.sav").write_bytes(b"x" * 9)
        os.utime(save / n / "world.sav", (2000 + i, 2000 + i))
    for n, run in (("2026-12-01 0100", "run-this"), ("2026-12-02 0100", "run-old")):
        (back / "region4" / n).mkdir(parents=True)
        (back / "region4" / f"{n}.fort.json").write_text(json.dumps({"world": "W", "site": "1430", "run": run}))
    was = backup.BACKUP_DIR, pin.current, pin.run_id
    backup.BACKUP_DIR = back
    pin.current = lambda: {"world": "W", "site": "1430", "save_dir": "region4", "df_path": str(d / "df")}
    pin.run_id = lambda: "run-this"
    try:
        names, _w = revive.load_candidates()
    finally:
        backup.BACKUP_DIR, pin.current, pin.run_id = was
    assert names == ["AI restore 2026-12-03 0100", "AI restore 2026-12-01 0100", "autosave 1", "region4"], names


@test("off switches: a config.json caught half written is read again, one that can't be read is said and not kept")
def _():
    p, was, asked = Path(tempfile.mkdtemp()) / "config.json", dfhack.CONFIG_PATH, switches_off._ASKED
    dfhack.CONFIG_PATH = p
    try:
        p.write_text('{"switches_off": ["night_guard')
        switches_off._ASKED = None
        assert switches_off.asked("night_guard_on") is False and switches_off._ASKED is None
        said = switches_off.apply()
        assert len(said) == 1 and "can't be read" in said[0], said
        whole = json.dumps({"switches_off": ["night_guard_on"]})
        threading.Timer(0.3, lambda: p.write_text(whole)).start()
        assert switches_off.config() == json.loads(whole)
        assert switches_off.asked("night_guard_on") is True
        p.unlink()
        t = time.monotonic()
        assert switches_off.config() == {} and switches_off.apply() == [] and time.monotonic() - t < 0.2      # (no config.json is no fault)
    finally:
        dfhack.CONFIG_PATH, switches_off._ASKED = was, asked


@test("setup_check: the game that answers once and no more is no 'Nothing is missing'")
def _():
    import bridge
    import selftest
    import setup_check as sc

    class DF:
        port = 5000

        def run(self, *a):
            raise dfhack.DFHackError("gone")
    was = dfhack.DFHack.from_config, bridge.Bridge.handshake, selftest.expected_bridge_version
    dfhack.DFHack.from_config = classmethod(lambda cls, c: DF())
    bridge.Bridge.handshake = lambda self: {"bridge_version": "1", "dfhack_version": "x"}
    selftest.expected_bridge_version = lambda: "1"
    try:
        c = sc.Check.__new__(sc.Check)
        c.rows, c.root = [], Path(tempfile.mkdtemp())
        c.live(None)
    finally:
        dfhack.DFHack.from_config, bridge.Bridge.handshake, selftest.expected_bridge_version = was
    assert sc.words(c.rows, say=lambda *_: None) == 1, c.rows


@test("a title script that always fails is given up after a while, with an alert, and no save is held worn for it")
def _():
    import night_guard
    import revive
    logs, t = [], [1_000_000.0]

    class DF:
        def run(self, *a):
            if a[0] == "ai-title":
                raise dfhack.DFHackError("ai-title is not a recognized command")
            return "NO-WORLD SITE= DFPATH="
    rv = revive.Reviver(logs.append, dfhack=DF(), launcher=lambda *_: None, clock=lambda: t[0])
    rv.candidates = lambda: (["region4"], "W")
    for _i in range(8 * 60):
        rv.tick()
        t[0] += 60
    assert sum("couldn't load" in x for x in logs) == night_guard.TOTAL_MAX and any("nothing more is tried" in x for x in logs), logs[-3:]
    assert not rv.tries.loads


@test("a restart that was only begun is not counted as done")
def _():
    import re
    import soak_report
    pat = dict(soak_report.EVENTS)["fresh starts (planned: saved, closed and reopened)"]
    assert not re.search(pat, "Fresh start: 3.0 h since the game loaded, calm: saving, closing and reopening.")
    assert re.search(pat, "Fresh start: done: the fort is loaded again, 110 s after the planned close (the save 'autosave 2').")


finish()
