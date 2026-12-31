"""Check the B14 rules on a rock hall. Run without paths to audit the library."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
import blueprint  # noqa: E402
from blueprint_halls import check  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="*", help="drawing or folder (default: the landmark library)")
    args = parser.parse_args()
    failed = False
    for path in args.path or [blueprint.LIBRARY_DIR]:
        for file in sorted(path.glob("*.json")) if path.is_dir() else [path]:
            try:
                bp = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError) as exc:
                print(f"{file.name}: {exc}")
                failed = True
                continue
            purpose = re.sub(r"_[0-9]+$", "", file.stem)
            _, reasons = blueprint.check_admission(bp, purpose)
            if reasons:
                failed = True
                for fault in reasons:
                    print(f"{file.name}: {fault['code']} {fault['words']}")
            else:
                print(f"{file.name}: OK")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
