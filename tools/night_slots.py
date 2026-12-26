r"""(0.117) The slots of a night's plan made ready: this code into each of them, and the games they play in.

    python tools\night_slots.py docs\night-plan-0117.json          look, then make what is missing
        [--look]                                                   only say what it would do

A night with four games needs four test folders with this very code. For each slot of the plan:
  its folder is there           this code is written over the bench's own copy; its config.json and logs stay
  it is not there               this code, then a test slot on the resting game of the fort "from" (scenario_slot.make),
  ... nor is its game           or, with "port", a new copy of that fort's game without its saves (scenario_slot.make_game)
Only folders named DFBench-...: a fort's folder (DF-AI...) is never written into, a slot with a "fort" job is left alone.
Nothing is made while a game, a keeper, a bench or a test suite runs. The games' saves are not touched.
Exit code 0 ready, 1 one could not be made, 2 something is in the way, 3 the plan can't be read.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

GAME_GB = 8.0                  # free on the disk before a game folder is copied (it is let go again if the copy breaks off)


def todo(spec: dict) -> tuple[str, str]:
    """(what is to be done with this slot, in words): "code", "slot", "game", "none" or "wrong"."""
    slot, game = Path(spec["slot_dir"]), Path(spec["game_dir"])
    if any(j.get("kind") == "fort" for j in spec.get("jobs") or []):
        return "none", "a fort's own folder: left alone"
    if not all(x.name.lower().startswith("dfbench") for x in (slot, slot.resolve())):      # (0.117: nor a link to a fort's)
        return "wrong", f"{slot} is no DFBench-... folder: nothing is written into it"
    if (slot / "config.json").is_file():
        return "code", f"this code into {slot}"
    fort = spec.get("from")
    if not fort:
        return "wrong", f'{slot} is not there, and the plan names no fort to make it "from"'
    if not (Path(fort) / "config.json").is_file():
        return "wrong", f"{fort} has no config.json"
    if game.is_dir() and spec.get("port") is not None:
        return "wrong", f"{game} is there without {slot}: a copy that broke off, or another's game. Take it away, or take \"port\" out of the plan"
    if game.is_dir():
        return "slot", f"{slot} made, on the resting game {game} of {fort}"
    if not isinstance(spec.get("port"), int):
        return "wrong", f'{game} is not there, and the plan names no "port" to make it with'
    return "game", f"{slot} made, and {game}, a copy of {fort}'s game without its saves"


def make(spec: dict, root: Path = ROOT, free=None) -> str | None:
    """Why it could not be made ready, or None."""
    import night_guard
    import night_rehearsal
    import scenario_slot
    what, words = todo(spec)
    if what in ("none", "wrong"):
        return words if what == "wrong" else None
    slot, game = Path(spec["slot_dir"]), Path(spec["game_dir"])
    if what == "game":
        gb = (free or night_guard.free_gb)(game.parent)
        if gb is not None and gb < GAME_GB:
            return f"only {gb:.1f} GB free on {game.anchor}: {GAME_GB:g} are wanted for a game's copy"
    slot.mkdir(parents=True, exist_ok=True)
    night_rehearsal.put_code(slot, root)
    if what == "slot":
        return scenario_slot.make(spec["from"], slot)
    return scenario_slot.make_game(spec["from"], slot, game, spec["port"]) if what == "game" else None


def main(argv=None, look=None) -> int:
    import night_queue as Q
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--look", action="store_true")
    a = ap.parse_args(argv)
    try:
        slots = Q.read_plan(a.plan)["slots"]
        rows = [(s, todo(s)) for s in slots]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"The plan can't be read: {type(e).__name__}: {e}")
        return 3
    for s, (_what, words) in rows:
        print(f"  {s.get('name')}: {words}")
    if any(w == "wrong" for _s, (w, _t) in rows):
        return 1
    if a.look:
        return 0
    way = Q.busy((look or Q.processes)())
    if way:
        print("Nothing was made. In the way: " + "; ".join(way))
        return 2
    for s, _t in rows:
        try:
            why = make(s)
        except OSError as e:
            why = f"{type(e).__name__}: {e}"
        if why:
            print(f"{s.get('name')}: NOT ready: {why}")
            return 1
    print("The slots are ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
