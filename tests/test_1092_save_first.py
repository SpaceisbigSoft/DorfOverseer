"""(0.109.2) Save first: a new level starts once its save is on the disk, not
once the save is asked for (GPT's audit).

    python tests/test_1092_save_first.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import overseer  # noqa: E402
try:
    import save_first  # noqa: E402
except ImportError:
    save_first = None
import test_overseer as TO  # noqa: E402


AHEAD = [0]                 # the clock save_first reads, seconds ahead of the real one
if save_first:
    save_first.time = NS(time=lambda: time.time() + AHEAD[0])


class Disk:
    """A portable game folder with this fort's save, last written an hour ago."""

    def __init__(self, b, save=True):
        TO._before()
        overseer.MEMORY_CACHE.clear()
        AHEAD[0] = 0
        self.df = Path(tempfile.mkdtemp())
        (self.df / "prefs").mkdir()
        (self.df / "prefs" / "portable.txt").write_text("", encoding="utf-8")
        (self.df / "save").mkdir()
        b.version = {**(getattr(b, "version", None) or {}), "df_path": str(self.df)}
        b._state["fort"]["save_dir"] = "region4-1430"
        if save:
            self.write("region4-1430", 3600)

    def write(self, name, ago):
        p = self.df / "save" / name
        p.mkdir(exist_ok=True)
        (p / "world.sav").write_bytes(b"\x01" * 4096)
        for x in (p / "world.sav", p):
            os.utime(x, (time.time() + AHEAD[0] - ago,) * 2)


def cycle(b, days=1):
    b.advance(days)
    overseer.one_cycle(b, autopilot=True, controls=b.status())


def later(seconds):
    AHEAD[0] += seconds


@test("asked for, not written: the level waits; written since: it starts, one save asked for")
def _():
    b = TO.young("autopilot", save_before_projects=True)
    d = Disk(b)
    cycle(b)
    cycle(b)
    assert "start_project" not in TO.kinds(b) and b.commands == ["quicksave"], (TO.kinds(b), b.commands)
    later(60)
    d.write("region4-1430", 1)                  # just being written: not whole yet
    cycle(b)
    assert "start_project" not in TO.kinds(b)
    d.write("region4-1430", 30)
    cycle(b)
    assert "start_project" in TO.kinds(b) and b.commands == ["quicksave"], b.commands


@test("the season's own autosave written meanwhile counts; an old one doesn't")
def _():
    b = TO.young("autopilot", save_before_projects=True)
    d = Disk(b)
    d.write("autosave 1", 900)
    cycle(b)
    later(60)
    cycle(b)
    assert "start_project" not in TO.kinds(b)
    d.write("autosave 2", 30)
    cycle(b)
    assert "start_project" in TO.kinds(b)


@test("no save in ten minutes: asked for again, the level still waits; no save folder at all: it starts")
def _():
    for save in (True, False):
        b = TO.young("autopilot", save_before_projects=True)
        Disk(b, save)
        cycle(b)
        later(700)
        cycle(b)
        assert ("start_project" in TO.kinds(b)) is (not save), save
        assert b.commands == ["quicksave"] * (2 if save else 1), b.commands


@test("co-pilot: one Yes lasts through the wait")
def _():
    b = TO.young("copilot", save_before_projects=True)
    d = Disk(b)
    cycle(b, 0)
    b.decisions[TO.asked(b)[0]["id"]] = "yes"
    cycle(b)
    b.decisions.clear()
    cycle(b)
    assert TO.asked(b) == [] and "start_project" not in TO.kinds(b)
    later(60)
    d.write("region4-1430", 30)
    cycle(b)
    assert "start_project" in TO.kinds(b)


@test("two levels in one cycle: one save serves both, and both start (each asked for its own save for ever)")
def _():
    from types import SimpleNamespace
    m, asked, said = SimpleNamespace(saved_before=""), [], []
    d = Path(tempfile.mkdtemp())
    (d / "prefs").mkdir()
    (d / "prefs" / "portable.txt").write_text("", encoding="utf-8")
    p = d / "save" / "region4-1430"
    p.mkdir(parents=True)

    def go(pid, t, df=d):
        return save_first.ready(m, pid, str(df) if df else None, "region4-1430", lambda: asked.append(t), said.append, now=t)

    def disk(t):
        (p / "world.sav").write_bytes(b"\x01" * 4096)
        for x in (p / "world.sav", p):
            os.utime(x, (t, t))
    disk(1000)
    assert not go("a", 5000) and not go("b", 5000) and not go("a", 5005) and not go("b", 5005)
    assert asked == [5000], asked
    disk(5006)
    assert go("b", 5030)
    m.saved_before = ""                         # b started: the next level has a save of its own
    assert not go("a", 5030) and asked == [5000, 5030]
    disk(5031)
    assert go("a", 5060)
    m.saved_before = "asked:5000:gone"          # long since asked for, by a level nobody wants now: a new save
    assert not go("a", 9000) and asked[-1] == 9000
    m.saved_before = ""                         # where the saves are isn't known: the asking counts, a little later
    assert not go("a", 9000, None) and not go("b", 9000, None) and go("b", 9020, None)


if __name__ == "__main__":
    sys.exit(finish())
