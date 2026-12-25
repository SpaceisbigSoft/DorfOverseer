"""Before an older version's files go back into this fort's folder: what 0.110 holds in the fort let go (docs/overnight.md).

    python "C:\\...\\DF-AI-F\\brain\\way_back.py"                 shows what it would let go; changes nothing
    python "C:\\...\\DF-AI-F\\brain\\way_back.py" --go            does it, and lets the game run half a day at a time until
                                                          nothing is left (--days: at most so many, 10)
    ... --keep-walls      the walls at the cavern seal's doors stay (a great beast stands behind them)

This fort's keeper is stopped, its game is open with the fort loaded. It spends no tokens and saves nothing: save and
close the game afterwards. Exit code: 0 nothing left, 1 something is left, 2 it did not run. The work is lua/ai-feat-way_back.lua's.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

STEP_TICKS = 600


def rows(reply: dict) -> list[str]:
    out = []
    for r in reply.get("steps") or []:
        if isinstance(r, dict) and r.get("state") != "nothing":
            said = f" ({r['said']})" if r.get("said") else ""
            out.append(f"  {r.get('state')}: {r.get('what')}, {r.get('n')} held, {r.get('left')} left{said}")
    return out


def run(bridge, go: bool = False, days: int = 10, keep_walls: bool = False, say=print) -> int:
    action = {"type": "way_back", **({"keep_walls": True} if keep_walls else {})}
    got = bridge.act({**action, "dry_run": True})
    if not got.get("ok"):
        say(f"Not run: {got.get('error')}")
        return 2
    if not go:
        say("\n".join(rows(got)) or "  nothing to let go")
        return 1 if got.get("left") else 0
    for turn in range(days * 1200 // STEP_TICKS + 1):
        got = bridge.act(action)
        if not got.get("ok"):
            say(f"Stopped: {got.get('error')}")
            return 2
        lines = rows(got)
        if lines or not turn:
            say(f"after {turn * STEP_TICKS / 1200:g} day(s):\n" + ("\n".join(lines) or "  nothing to let go"))
        if not got.get("left"):
            say("Nothing is left. Save the game and close it.")
            return 0
        if turn < days * 1200 // STEP_TICKS:
            bridge.run_ticks(STEP_TICKS)              # (the game pauses itself after them)
            bridge.wait_for_run(STEP_TICKS)
    say("Something is left after all the days: send Claude these lines before going back.")
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Let go what 0.110 holds in this fort, before an older version goes back.")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--keep-walls", action="store_true")
    args = ap.parse_args(argv)
    import keeper
    from bridge import Bridge
    from dfhack import DFHackError
    from expected_bridge import EXPECTED_BRIDGE_VERSION as want
    lock = keeper.single_instance()                  # (held till the end: no keeper starts meanwhile)
    if lock is None:
        print("This fort's keeper runs: stop it first (S, Y).")
        return 2
    try:
        bridge = Bridge()
        have = bridge.handshake().get("bridge_version")
        if have != want:
            print(f"The game holds bridge {have}, this folder {want}: nothing done.")
            return 2
        return run(bridge, args.go, max(1, args.days), args.keep_walls)
    except DFHackError as e:
        print(f"Not done: {str(e)[:300]}")
        return 2
    finally:
        keeper.release_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
