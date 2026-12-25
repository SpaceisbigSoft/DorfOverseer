"""A fort's saga made from its kept journals and season reports, for a look or a sample.

    python tools/saga_from_journals.py <logs/forts/<fort> folder> [--out folder] [--rewrite] [--old] [--measure]

Reads journal*.jsonl (and states/*.json for heads, places and artifacts' names),
writes saga.jsonl and saga.md into --out (never into the fort's folder); without
--out the book is printed. --rewrite starts from the fort's own saga.jsonl (it holds
what only the report knew: offices, weddings, halls) and tells its stories again with
the journals' marches. --old: the tales of before 0.110. --measure: how it reads.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))

import saga  # noqa: E402
import saga_news  # noqa: E402
import saga_words  # noqa: E402
from util import date_tick  # noqa: E402


def build(folder: Path, states: bool = True, tales: bool = False) -> saga.Saga:
    s = saga.Saga(rows=[], tales=tales, news=tales)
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


def rewrite(folder: Path, tales: bool = True) -> saga.Saga:
    """The fort's kept rows, their stories told again; marches from the journals."""
    old = saga.read(folder)
    told = {r["id"]: r for r in old if r["kind"] == "story"}
    s = saga.Saga(rows=[r for r in old if r["kind"] not in ("story", "raid")], tales=tales, news=tales)
    key = json.loads(next(iter((folder / "journal.jsonl").open(encoding="utf-8")), "{}")).get("fort")
    s.st["seed"] = str(key or folder.name)
    marches = [e for e in saga.new_lines(folder / "journal.jsonl", {}) if e.get("kind") == "mission" and e.get("event") in ("out", "back")]
    marches.sort(key=lambda e: date_tick(e.get("date")))
    seasons = sorted({saga.season_no(r["t"]) for r in old if r["kind"] != "story"})
    for n in range(seasons[0], seasons[-1] + 1) if seasons else ():
        end = (n + 1) * saga.SEASON_TICKS - 1
        while tales and marches and date_tick(marches[0]["date"]) <= end:
            s.march(marches[0], date_tick(marches[0]["date"]))
            saga_news.line(s, marches[0], date_tick(marches.pop(0)["date"]))
        y, season = saga.season_of(n)
        pop = (told.get(f"story:{y}:{season}") or {}).get("pop")
        old_row = told.get(f"story:{y}:{season}") or {}
        away = old_row.get("away") if old_row.get("whole") else -1 if tales and pop is not None and s.on_the_road(end) else None
        if not tales and isinstance(away, int) and away > 0:
            pop -= away
        s.tell(n, pop=pop, away=away, again=True)
    s.rows.sort(key=lambda r: r["t"])
    return s


def measure(rows: list) -> list[str]:
    import saga_tales
    out = []
    for y in sorted({r["y"] for r in rows if r["kind"] == "story"}):
        n = sum(len(saga_tales.sentences(r.get("text") or "")) for r in rows if r["kind"] == "story" and r["y"] == y)
        share, name = saga_tales.subject_share(rows, y)
        out.append(f"{y}: {n} sentences, most about {name or 'nobody'} ({share:.0%})")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--rewrite", action="store_true")
    ap.add_argument("--old", action="store_true")
    ap.add_argument("--measure", action="store_true")
    a = ap.parse_args()
    s = rewrite(a.folder, not a.old) if a.rewrite else build(a.folder, tales=not a.old)
    if a.measure:
        print("\n".join(measure(s.rows)))
        return 0
    import saga_tales
    text = (saga_words if a.old else saga_tales).book(s.rows, s.st.get("fort") or "the fort")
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
