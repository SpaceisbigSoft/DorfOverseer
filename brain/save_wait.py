"""(0.114) DF saving itself is waited for, not asked into.

The status poll says `saving` from the moment a save is asked for (DF's season save, DFHack's quicksave) until it is on
the disk. The loop saw it and went on: a cycle begun then sent its orders into the save (one batch waited 3.8 s, another
5.2 s, counted as the AI's own time: half of the 207 ms a day "waiting" in the fourth game, 40% of the 125), and the next
poll gave up after 10 s ("did not answer", 11 times), dropped the connection, slept 10 s and asked `version`, which hung
for the 6-9 s the save still took. Orders given between two steps of a save are also half in it and half not.

Now nothing but one patient status goes to the game until it says the save is over. `save_wait_on` False (or its name in
config.json's switches_off): as before."""

from __future__ import annotations

import time

CONFIG = {"save_wait_on": True}
EVERY_S = 1.0
ANSWER_S = 60.0            # one answer's time: far under the keeper's 10 minutes without a heartbeat
MOST_S = 900.0             # a save longer than this (2-10 minutes were seen): the loop goes on as before
COUNT = {"times": 0, "ms": 0.0}


def on() -> bool:
    try:
        from switches_off import asked
        if asked("save_wait_on"):
            return False
        from planner_config import PLANNER_CONFIG
        return bool(PLANNER_CONFIG.get("save_wait_on", CONFIG["save_wait_on"]))
    except Exception:  # noqa: BLE001
        return CONFIG["save_wait_on"]


def wait_out(bridge, beat=lambda: None, sleep=None, clock=None) -> str:
    """Wait until the game says it no longer saves: "over"; "gone" (the game closed), "broke" (another fault) or
    "long" (MOST_S over) leave the rest to the loop. Never raises but for Ctrl-C."""
    from dfhack import DFHackError, GameNotRunning, NoAnswer
    sleep, clock = sleep or time.sleep, clock or time.monotonic
    begun = clock()
    COUNT["times"] += 1
    try:
        while clock() - begun < MOST_S:
            sleep(EVERY_S)
            beat()
            try:
                st = bridge.status(patience=ANSWER_S)
            except GameNotRunning:
                return "gone"
            except NoAnswer:
                continue
            except (DFHackError, ValueError):
                return "broke"
            if not st.get("saving"):
                return "over"
        return "long"
    finally:
        COUNT["ms"] += (clock() - begun) * 1000
