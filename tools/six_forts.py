"""(0.109 v3-sixforts) Six forts that differ: each folder's config.json and the keepers' presets made ready.

    python tools/six_forts.py                 what would be written, and what still makes them alike
    python tools/six_forts.py --apply         write it (each old config.json is kept in logs/config-history)
    python tools/six_forts.py --twins --apply back: one preset, one seed, no ruler (an A/A or an A/B run)
    --docs <folder>                           where DF-AI, DF-AI-B ... are (default: beside this folder, else Documents)

Each fort gets a preset (DF-AI/logs/fort-presets.txt, read by keepers-common.ps1), a scripted ruler with a
charter of its own (config.json "ruler_mode", "ruler_charter"; no tokens) and its own seed (no "fort_seed").
It starts nothing: the fresh forts and the keepers come after (docs/two-forts.md, "Six forts that differ").
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

import fort_seed  # noqa: E402
import scorecard  # noqa: E402
from dfhack import write_atomic  # noqa: E402

FORTS = {"A": "DF-AI", "B": "DF-AI-B", "C": "DF-AI-C", "D": "DF-AI-D", "E": "DF-AI-E", "F": "DF-AI-F"}
# fort: (preset, charter of ruler_charter.EXAMPLES)
CAST = {"A": ("War-hold", "The Warden"), "B": ("Monastery", "The Abbot"), "C": ("Merchant city", "The Host"),
        "D": ("Hermit hold", "The Hidden"), "E": ("Deep mine", "The Maker"), "F": ("Garden fort", "The Founder")}
PRESETS = "fort-presets.txt"


def wanted(cfg: dict, letter: str, twins: bool) -> dict:
    """The fort's config.json as it should be; every other key is left alone."""
    out = dict(cfg)
    out.pop("stairsite_seed", None)              # (one number for all, or one of its own: it beats the fort's seed)
    if twins:
        out.pop("ruler_charter", None)
        out.update({"ruler_mode": "off", fort_seed.KEY: 0})
    else:
        out.pop(fort_seed.KEY, None)
        for key in ("ruler_on", "charter_on", "stairsite_on"):       # switched off, the charter or the stair would not count
            if key in out and out[key] is not True:
                del out[key]
        out.update({"ruler_mode": "scripted", "ruler_charter": CAST[letter][1]})
    return out


def look(docs: Path, twins: bool = False) -> tuple[dict, list[str]]:
    """({letter: (config path, old, new)}, what is wrong)."""
    rows, wrong = {}, []
    for letter, name in FORTS.items():
        p = docs / name / "config.json"
        try:
            cfg = json.loads(p.read_text(encoding="utf-8-sig"))
            if not isinstance(cfg, dict):
                raise ValueError("not an object")
        except (OSError, ValueError) as e:
            wrong.append(f"{letter}: {p} can't be read ({e})")
            continue
        rows[letter] = (p, cfg, wanted(cfg, letter, twins))
        if not (docs / name / "brain" / "fort_seed.py").is_file():
            wrong.append(f"{letter}: {name} has no brain/fort_seed.py: it is older than 0.109")
    for key, default in (("dfhack_port", 5000), ("df_launch", ""), ("df_save_dir", "")):
        seen = Counter(str(cfg.get(key) or default).casefold() for _p, cfg, _n in rows.values())
        for v, n in seen.items():
            if n > 1 and v:
                wrong.append(f"{n} forts share {key} {v}: they would play one game")
    return rows, wrong


def write(docs: Path, rows: dict, twins: bool, now: datetime) -> list[str]:
    said, stamp = [], now.strftime("%Y%m%d-%H%M%S")
    for letter, (p, old, new) in rows.items():
        if new == old:
            said.append(f"{letter}: config.json was right already")
            continue
        keep = p.parent / "logs" / "config-history" / f"config-{stamp}.json"
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, keep)
        write_atomic(p, json.dumps(new, indent=2, ensure_ascii=False) + "\n")
        said.append(f"{letter}: config.json written (the old one: {keep})")
    f = docs / FORTS["A"] / "logs" / PRESETS
    f.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {'one preset for all: aa-preset.txt' if twins else 'six forts that differ'} (tools/six_forts.py, {stamp})"]
    if not twins:
        lines += [f"{k} = {preset}" for k, (preset, _c) in CAST.items()]
    write_atomic(f, "\n".join(lines) + "\n")
    return said + [f"presets: {f}"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--docs", type=Path, default=scorecard.docs_folder(ROOT))
    ap.add_argument("--twins", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    rows, wrong = look(a.docs, a.twins)
    for letter, (_p, _old, new) in rows.items():
        who = "the shared preset, no ruler, the twins' seed" if a.twins else \
            f"{CAST[letter][0]}, {CAST[letter][1]}, its own seed"
        print(f"{letter}  {FORTS[letter]:8}  port {new.get('dfhack_port', 5000)}  {who}")
    for w in wrong:
        print("WRONG:", w)
    if wrong:
        print("Nothing written.")
        return 1
    if not a.apply:
        print("Nothing written: add --apply.")
        return 0
    for line in write(a.docs, rows, a.twins, datetime.now()):
        print(line)
    print("It counts for forts begun fresh from now on; keepers that run must be started again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
