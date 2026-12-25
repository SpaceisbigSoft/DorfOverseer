r"""(0.110, 1.3) Starting points: saves of several ages kept whole, for the night queue ("save": "point:<name>").

    python tools\starting_points.py list   --store "D:\DF-starting-points"
    python tools\starting_points.py add    --store ... --name A-year6 --from "D:\DF-F\old-saves\2026-11-25-F\region4" --year 6 [--note "..."]
    python tools\starting_points.py check  --store ...                 is each still as it was put there?
    python tools\starting_points.py copy   --store ... --name A-year6 --game "D:\DF-C" --as "AI Run by hand"

The save a point is made from is only read, a point is never written again, and nothing is overwritten
(brain/night_saves.py). Add one while its game is closed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
import night_saves as NS  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("cmd", choices=["list", "add", "check", "copy"])
    ap.add_argument("--store", required=True)
    for k in ("--name", "--from", "--note", "--game", "--as"):
        ap.add_argument(k, dest=k.strip("-") + "_")
    ap.add_argument("--year", type=float)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "add":
            p = NS.add(a.store, a.name_, a.from_ or "", a.year, a.note_ or "")
            print(f"{a.name_}: {p['mb']} MB kept, from {p['from']}")
        elif a.cmd == "copy":
            print(NS.copy_into(a.store, a.name_, a.game_ or "", a.as_ or ""))
        else:
            bad = 0
            for n, p in NS.read(a.store).items():
                how = ""
                if a.cmd == "check":
                    try:
                        NS.find(a.store, n)
                        how = "whole  "
                    except ValueError as e:
                        how, bad = f"BAD: {e}  ", bad + 1
                print(f"{n:24} year {p.get('year') if p.get('year') is not None else '?':<5} {p.get('mb')} MB  {how}{p.get('from')}  {p.get('note') or ''}")
            return 1 if bad else 0
    except (ValueError, OSError) as e:
        print(f"Refused: {e}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
