"""(0.118y, after-long) No false fail of a long run: a fort shut or a process gone at the one look after a crash drill has time to
come right; a source save of another game, played meanwhile by its owner, is not this run's doing.

    python tests/test_118y_after-long_verdicts.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import night_drill as D  # noqa: E402
import night_long as L  # noqa: E402

SHUT = {"why": [D.SHUT], "threat": False}
OPEN = {"why": [], "threat": False}


class Fort:
    """A run whose overseer was killed and is back; `calm(t)` is its word of the gates, `alive(t)` its processes."""

    def __init__(self, calm, alive=lambda t: True):
        self.rundir, self.t, self.said = Path(tempfile.mkdtemp(prefix="drill-")), 0.0, []
        self.calm, self.alive = calm, alive
        self.info = {}

    def keeper_pid(self):
        return 1

    def overseer_pid(self):
        return 3 if self.alive(self.t) else None

    def pids(self):
        return [9]

    def ticks(self):
        return int(self.t * 100), self.t

    def play(self):
        """The one row of the drill, and when it was settled (seconds after the first cycle back)."""
        d = D.Drill(self, ["overseer"], self.said.append, clock=lambda: self.t)
        d.todo, d.now = [], {"fault": "overseer", "at": 0.0, "keeper": 1, "overseer": 2, "games": [9]}
        f = self.rundir / "calm.json"
        try:
            while not d.finished and self.t < 5000:
                self.t += 5
                f.write_text(json.dumps(self.calm(self.t)))
                os.utime(f, (self.t, self.t))
                d.step()
            return d.rows[-1], self.t
        finally:
            shutil.rmtree(self.rundir)


@test("the gates still shut at the one look after the gap, open a little later: back in play, no fail")
def _():
    row, at = Fort(lambda t: SHUT if t < D.GAP_S + 60 else OPEN).play()
    assert row["outcome"] == "pass" and at < D.GAP_S + 120, (row, at)


@test("a planned restart just at the end of the gap (no overseer for two minutes): no fail either")
def _():
    row, _at = Fort(lambda t: OPEN, lambda t: not D.GAP_S - 20 < t < D.GAP_S + 100).play()
    assert row["outcome"] == "pass", row


@test("gates that stay shut, and an overseer gone for good, fail as before, only later")
def _():
    row, at = Fort(lambda t: SHUT).play()
    assert row["outcome"] == "fail" and "stood shut" in row["why"] and D.GAP_S + D.LATE_S <= at < 5000, (row, at)
    row, _at = Fort(lambda t: OPEN, lambda t: t < 200).play()
    assert row["outcome"] == "fail" and "did not go on" in row["why"], row


@test("all in order at the gap's end: settled there and then")
def _():
    row, at = Fort(lambda t: OPEN).play()
    assert row["outcome"] == "pass" and at <= D.GAP_S + 15, (row, at)


def after(source_in_game: bool) -> L.CopyRun:
    """A run at its end whose source was written while it played."""
    t = Path(tempfile.mkdtemp(prefix="source-"))
    try:
        game = t / "DF-Bench2"
        src = (game if source_in_game else t / "Dwarf Fortress") / "save" / "autosave 3"
        (game / "save").mkdir(parents=True)
        src.mkdir(parents=True)
        (src / "world.sav").write_text("old")
        r = L.CopyRun.__new__(L.CopyRun)
        r.game, r.copy, r.source, r.info = game, game / "save" / "AI Run x", src, {}
        r.before = L.SB.stamps(src)
        (src / "world.sav").write_text("played on by its owner")
        r.saves_after()
        return r
    finally:
        shutil.rmtree(t)


@test("the source is another game's save and its fort was played meanwhile: told, the run holds")
def _():
    r = after(False)
    assert r.info["source_untouched"] is False and "own game" in r.info["source_note"]


@test("the source lies in the run's own game and changed: an error, as before")
def _():
    try:
        after(True)
    except RuntimeError as e:
        assert "SOURCE SAVE CHANGED" in str(e)
    else:
        raise AssertionError("passed over")


if __name__ == "__main__":
    finish()
