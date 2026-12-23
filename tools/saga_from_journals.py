"""A fort's saga made from its kept journals and season reports, for a look or a sample.

    python tools/saga_from_journals.py <logs/forts/<fort> folder> [--out folder]

Reads journal*.jsonl (and states/*.json for heads, places and artifacts' names),
writes saga.jsonl and saga.md into --out (never into the fort's folder); without
--out the book is printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))

import saga  # noqa: E402
import saga_words  # noqa: E402
from util import date_tick  # noqa: E402


def build(folder: Path, states: bool = True) -> saga.Saga:
    s = saga.Saga(rows=[])
    looks = []
    for p in (folder / "states").glob("*.json") if states else ():
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        looks.append((date_tick(st.get("date")), st))
    looks.sort(key=lambda x: x[0])
    for e in saga.new_lines(folder / "journal.jsonl", s.st):
        d = e.get("date")
        t = date_tick(d) if isinstance(d, dict) else 0
        while looks and t >= looks[0][0]:
            at, st = looks.pop(0)
            s.look_places(st)
            s.names(st)
            s.live = True
            s.clock(at)
            s.look(st)
            s.live = False
        s.take(e)
    s.retell()
    return s


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    s = build(a.folder)
    text = saga_words.book(s.rows, s.st.get("fort") or "the fort")
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / saga.FILE).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in s.rows), encoding="utf-8")
        (a.out / saga.BOOK).write_text(text, encoding="utf-8")
        print(f"{len(s.rows)} rows in {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
