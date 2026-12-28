"""(0.110, 2.11) Crash drills: in a long run on a copy (brain/night_long.py), five things go wrong on purpose,
one after another, and each time the fort must be back in play within ten minutes with nobody's hand on it.

  second_keeper  another keeper is started on the same run: it must refuse and end; the first one works on
  overseer       the overseer is killed: its keeper starts it again
  keeper         the keeper is killed: the run (at night: the queue; a real fort's: the watchdog) starts one, which
                 first ends the overseer the dead one left
  game           the game is killed: the reviver opens it and loads the newest save
  torn_save      the game is saved and killed and that save's end is zeroed, as a blue screen does: it must be
                 passed over, an older one loaded

"Back" is the overseer's next full cycle after the fault, with one keeper and one overseer alive. Then the fort
is left alone for GAP_S, and must not stand shut with no danger there (logs/calm.json). (0.118y) What one look finds
wrong then (gates shut a day after a siege, a planned restart just under way) has LATE_S to pass. The queue never drills a
real fort: only processes and saves the run itself made are touched. Off: "crash_drill_on".
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import night_guard
from util import load_json

FAULTS = ("second_keeper", "overseer", "keeper", "game", "torn_save")
BACK_S = 600
GAP_S = 300                      # played between two faults
LATE_S = BACK_S                  # what is not in order at the gap's end is looked at for so long before it is a fail
REFUSE_S = 60
FRESH_S = 180                    # the last cycle no older than this when the gap is over
UNREAD_MAX = 60                  # looks in a row
TEAR_S = 20                      # the killed game's hold on its save, or a scanner's, is over within this
SHUT = "the AI's gates are shut"


class Drill:
    def __init__(self, slot, faults, log, clock=time.time, off: bool = False):
        self.s, self.log, self.clock = slot, log, clock
        if not night_guard.on("crash_drill_on") or off:
            faults = []
        want = FAULTS if faults is True or faults == ["all"] else tuple(faults)
        self.bad = [f for f in want if f not in FAULTS]
        self.todo = [f for f in want if f in FAULTS] if not self.bad else []
        self.rows: list[dict] = [{"fault": f, "outcome": "void", "why": "no such fault"} for f in self.bad]
        self.now: dict | None = None
        self.calm_since = None
        self.unread = 0

    @property
    def finished(self) -> bool:
        return not self.todo and self.now is None

    def tick(self) -> None:
        """(0.118) A file just being written can't be read on Windows for a moment: looked at again at the next look, as
        night_long.play does with its own; until then one such moment ended the whole run."""
        try:
            self.step()
            self.unread = 0
        except OSError:
            self.unread += 1
            if self.unread > UNREAD_MAX:
                raise

    def step(self) -> None:
        t = self.clock()
        if self.now is None:
            if not self.todo:
                return
            if self.s.ticks() is None or not self.whole():
                self.calm_since = None
                return
            self.calm_since = t if self.calm_since is None else self.calm_since
            if t - self.calm_since >= GAP_S:
                self.strike(self.todo[0])
            return
        n = self.now
        if n.get("back_s") is None:
            why = self.back(n)
            if why is None:
                n["back_s"], n["back_at"] = round(self.clock() - n["at"]), self.clock()
                self.log(f"Drill: {n['fault']}: back in play after {n['back_s']} s")
            elif t - n["at"] > BACK_S:
                self.done("fail", f"not back in {BACK_S // 60} minutes: {why}")
        elif t - n["at"] - n["back_s"] >= GAP_S:
            still, shut = self.stopped(n, t), self.shut(n)
            if (still or shut is not False) and t - n["back_at"] < GAP_S + LATE_S:
                if not n.get("late"):
                    n["late"] = True
                    self.log(f"Drill: {n['fault']}: not in order yet ({still or ('the gates are shut' if shut else 'no word of the gates')}): "
                             f"looked at for {LATE_S // 60} minutes more")
                return
            if still:
                self.done("fail", f"back in play after {n['back_s']} s, but it did not go on: {still}")
            elif shut is None:
                self.done("void", "it played on, but no fresh word tells whether the fort stood shut (calm.json)")
            elif shut:
                self.done("fail", "the fort stood shut afterwards, with no danger on the map")
            else:
                self.done("pass", f"back in play after {n['back_s']} s")

    def done(self, outcome: str, why: str) -> None:
        n, self.now = self.now, None
        self.calm_since = self.clock() if outcome == "pass" else None        # (the gap after it was played already)
        if outcome == "pass" and self.todo:
            self.calm_since -= GAP_S
        self.rows.append({"fault": n["fault"], "outcome": outcome, "why": why, "back_s": n.get("back_s")})
        self.log(f"Drill: {n['fault']}: {outcome.upper()}: {why}")

    def whole(self) -> bool:
        return self.s.keeper_pid() is not None and self.s.overseer_pid() is not None and bool(self.s.pids())

    def stopped(self, n: dict, t: float) -> str | None:
        """Why the play after the fault did not go on to the end of the gap, or None."""
        if not self.whole():
            return "a process of it was gone again"
        got = self.s.ticks()
        if got is None or got[1] <= n["back_at"]:
            return "no cycle after the first"
        return f"the last cycle {t - got[1]:.0f} s ago" if t - got[1] > FRESH_S else None

    def shut(self, n: dict) -> bool | None:
        """None: no word of it since the fault."""
        f = Path(self.s.rundir) / "calm.json"
        d = load_json(f, None)
        if not isinstance(d, dict) or not isinstance(d.get("why"), list) or f.stat().st_mtime < n["at"]:
            return None
        return SHUT in (d.get("why") or []) and d.get("threat") is False

    def strike(self, fault: str) -> None:
        s = self.s
        games = s.pids()
        n = {"fault": fault, "at": self.clock(), "keeper": s.keeper_pid(), "overseer": s.overseer_pid(), "games": games or []}
        self.now = n
        if self.todo[:1] == [fault]:             # (not before: a file held for a moment above took the fault off the list unstruck)
            self.todo.pop(0)
        if games is None:
            return self.done("void", "which game runs here could not be told: nothing was struck")
        self.log(f"Drill: {fault}: now")
        try:
            if fault == "second_keeper":
                with (Path(s.rundir) / "second-keeper.txt").open("w", encoding="utf-8") as out:
                    p = subprocess.Popen(s.keeper_cmd(), cwd=str(s.slot), stdin=subprocess.DEVNULL, stdout=out, stderr=out)
                    try:
                        code = p.wait(REFUSE_S)
                    except subprocess.TimeoutExpired:
                        night_guard.kill(p.pid, tree=True)       # (what it started too: an overseer of its own would play on)
                        p.wait(30)
                        code = None
                if code != 1:
                    self.done("fail", "a second keeper went to work beside the first" if code is None else f"the second keeper ended with {code}, not 1")
                    return
            elif fault in ("overseer", "keeper"):
                if not night_guard.kill(n[fault]):
                    self.done("void", f"the {fault} could not be killed")
                    return
            else:
                if fault == "torn_save":
                    name = s.save_game()
                    if not name:
                        self.done("void", f"no save to tear: {s.info.get('last_save')}")
                        return
                    n["torn"] = name
                for pid in s.pids() or []:
                    night_guard.kill(pid)
                    if s.proc is not None:
                        s.proc.poll()
                if fault == "torn_save":
                    tear(Path(s.root) / n["torn"] / "world.sav")
            n["at"] = self.clock()              # (the save before it took its own time)
        except Exception as e:  # noqa: BLE001
            self.done("void", f"{type(e).__name__}: {str(e)[:200]}")

    def back(self, n: dict) -> str | None:
        """Why it is not back in play yet, or None."""
        s, got = self.s, self.s.ticks()
        keeper, overseer, games = s.keeper_pid(), s.overseer_pid(), s.pids() or []
        if keeper is None or overseer is None or len(games) != 1:
            return f"keeper {keeper}, overseer {overseer}, games {games}"
        f = n["fault"]
        if f == "second_keeper" and (keeper, overseer) != (n["keeper"], n["overseer"]):
            return "the first keeper did not work on"
        if f in ("overseer", "keeper") and overseer == n["overseer"] or f == "keeper" and keeper == n["keeper"]:
            return "the old process is still there"
        if f in ("game", "torn_save") and games[0] in n["games"]:
            return "the old game is still there"
        if got is None or got[1] <= n["at"] + 1:
            return "no cycle since"
        if n.get("torn") and load_json(Path(s.rundir) / "last-fort.json", {}).get("save_dir") == n["torn"]:
            return "the torn save is what is played"
        return None


def tear(sav: Path) -> None:
    """The end of a world.sav zeroed, its size kept: what a power cut leaves (brain/save_check.py)."""
    size = sav.stat().st_size
    n = min(size, max(2 << 20, size // 2))
    end = time.monotonic() + TEAR_S
    while True:                              # (Windows: still held for a moment after the kill)
        try:
            f = sav.open("r+b")
            break
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(0.5)
    with f:
        f.seek(size - n)
        left = n
        while left:
            part = min(left, 1 << 20)
            f.write(b"\0" * part)
            left -= part
