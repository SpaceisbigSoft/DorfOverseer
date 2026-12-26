"""(0.114 speed) DF saving itself is waited for, not asked into (brain/save_wait.py, the main loop).

    python tests/test_114_speed_save.py
"""

from __future__ import annotations

import os
import sys
import time

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import bridge as B  # noqa: E402
import overseer  # noqa: E402
import save_wait  # noqa: E402
from dfhack import GameNotRunning, NoAnswer  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

LIMIT = 10.0


def play(seconds, saves, seen=2.0, closes=None):
    """The real main loop on a fake game at 100 ticks a second. saves: [(from, to)]: the game says `saving` for `seen`
    seconds, then answers nothing until the end. Returns (what was asked while it saved, said, handshakes, cycles)."""
    clock, asked, said, hands, cycles = [5000.0], [], [], [0], []

    def t():
        return clock[0] - 5000.0

    def saving():
        return next((s for s in saves if s[0] <= t() < s[1]), None)

    def call(name, limit=LIMIT):
        if closes is not None and t() >= closes:
            raise GameNotRunning("closed")
        s = saving()
        if s:
            asked.append((name, round(t(), 1)))
            if t() >= s[0] + (s[2] if len(s) > 2 else seen):                  # it stands: the answer comes with the save's end, or not at all
                left = s[1] - t()
                clock[0] += min(left, limit)
                if left > limit:
                    raise NoAnswer(f"DFHack did not answer within {limit}s")
        return s

    class Game:
        def __init__(self):
            self.version, self.pending = {}, []

        def handshake(self):
            hands[0] += 1
            call("version")
            return {"bridge_version": "x", "dfhack_version": "y"}

        def status(self, patience=None):
            s = call("patient" if patience else "status", patience or LIMIT)
            still = sum(max(0, min(t(), b) - a) for a, b, *_ in saves)
            return {"ok": True, "in_fort": True, "paused": False, "halted": False, "decisions": {}, "fps": 100,
                    "events_waiting": 0, "saving": True if s and saving() else None,
                    "date": {"year": 250, "tick": int((t() - still) * 100) + 5000, "day": 5, "month": "Granite"}}

        def act(self, a):
            call(a["type"])
            return {"ok": True}

    def sleep(s):
        clock[0] += s
        if t() >= seconds:
            raise KeyboardInterrupt

    def one_cycle(bridge, *a, **kw):
        cycles.append(round(t(), 1))
        call("cycle")
        clock[0] += 0.5
    real = (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep, time.monotonic)
    overseer.Bridge, sys.argv = Game, ["overseer.py", "--autopilot"]
    overseer.one_cycle, overseer._leave_open, overseer.say = one_cycle, (lambda b: None), said.append
    time.sleep, time.monotonic = sleep, (lambda: clock[0])
    os.environ["DFAI_PIN"] = "1"
    overseer.PIN_SEEN.update(checked=True, refused=None)
    try:
        overseer.main()
    except KeyboardInterrupt:               # (the time was up in one of the loop's own waits)
        pass
    finally:
        (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep,
         time.monotonic) = real
        os.environ.pop("DFAI_PIN", None)
    return asked, [str(x) for x in said], hands[0], cycles


def names(asked):
    return {n for n, _ in asked}


# a day is 12 s: the save begins just before a cycle is due
SAVE = [(35.0, 62.0)]


@test("a save seen: only one patient question, no cycle in it, the same connection after it; time goes on at once")
def _():
    asked, said, hands, cycles = play(120, SAVE, seen=4.0)
    assert names(asked) <= {"status", "patient"} and "patient" in names(asked), asked
    assert sum(n == "status" for n, _ in asked) == 1 and hands == 1, (asked, hands)
    assert not [c for c in cycles if 35 <= c < 62] and [c for c in cycles if 62 <= c <= 75], cycles
    assert sum("DF is saving itself" in x for x in said) == 1 and not any("Problem" in x for x in said), said


@test("switched off: the cycle and the questions of before go into the save")
def _():
    old = PLANNER_CONFIG.get("save_wait_on")
    PLANNER_CONFIG["save_wait_on"] = False
    try:
        asked, said, hands, _c = play(120, SAVE, seen=4.0)
    finally:
        PLANNER_CONFIG.pop("save_wait_on") if old is None else PLANNER_CONFIG.update(save_wait_on=old)
    assert hands > 1 and "patient" not in names(asked) and len(asked) > 2, (asked, hands)


@test("a second save seen, its first poll unanswered: after a save it is known for one, and waited for")
def _():
    asked, said, hands, cycles = play(200, [(35.0, 62.0), (100.0, 127.0, 0.0)], seen=4.0)
    assert hands == 1 and [c for c in cycles if 127 <= c < 145], (hands, cycles, asked)


@test("the game closed in its save: the loop waits for a game as ever")
def _():
    _a, said, _h, _c = play(80, SAVE, seen=4.0, closes=50.0)
    assert any("isn't running" in x for x in said), said


@test("(mend) closed in a save that began unseen: said so at once, not taken for a save still going on")
def _():
    _a, said, _h, _c = play(200, [(35.0, 62.0), (100.0, 300.0, 0.0)], seen=4.0, closes=112.0)
    assert any("isn't running" in x for x in said), said
    assert not any("doesn't answer until it's done" in x for x in said), said


@test("a save over a minute long is asked again, patiently; one that never ends is left after 15 minutes")
def _():
    clock, asks = [0.0], []

    class Game:
        def __init__(self, end):
            self.end = end

        def status(self, patience=None):
            asks.append(patience)
            left = self.end - clock[0]
            clock[0] += min(max(0, left), patience)
            if left > patience:
                raise NoAnswer("did not answer")
            return {"saving": None}

    def sleep(s):
        clock[0] += s
    before = dict(save_wait.COUNT)
    beats = []
    assert save_wait.wait_out(Game(150), lambda: beats.append(1), sleep, lambda: clock[0]) == "over"
    assert len(asks) == 3 == len(beats) and save_wait.COUNT["times"] == before["times"] + 1
    assert 149_000 < save_wait.COUNT["ms"] - before["ms"] < 155_000
    assert save_wait.wait_out(Game(1e9), lambda: None, sleep, lambda: clock[0]) == "long"


@test("a patient question is in neither the AI's time nor the polls'")
def _():
    class Df:
        def run_json(self, *a, timeout=None):
            assert a == ("ai-bridge", "status") and timeout in (None, 60.0)
            return {"ok": True, "in_fort": True}
    b = B.Bridge(Df())
    ai, poll = dict(B.CALL_MS), dict(B.CALL_POLL)
    b.status(patience=60.0)
    assert B.CALL_MS == ai and B.CALL_POLL == poll
    b.status()
    assert B.CALL_POLL["calls"] == poll["calls"] + 1


finish()
