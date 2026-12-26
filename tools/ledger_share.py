"""(0.118, 3.9) How much of what a fort did has a verdict: the journal held against the effect ledger.

    python tools/ledger_share.py <a fort's folder, or any folder above> ... [--least 20] [--json out.json]

Each action the game did ("ok", no dry run, nothing "waiting" or "nothing to do") is one of

    judged    the ledger has a verdict for it: seen, late, never, undone
    unknown   it was followed, and no report could tell
    no check  no check of brain/effects is for this answer (by the code beside this file, not the one that played)
    no word   there is a check now and no line in effects.jsonl: the check is newer than the game
    open      its days were not over when the run ended: left out of the share

What only looks (effects.LOOKS) is left out, and so is an answer that says itself that nothing was changed (EMPTY).
The milestone of the plan is 90% judged of all but the open. "no word" counts against it: only a game settles those.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

BRAIN = str(Path(__file__).resolve().parent.parent / "brain")
if BRAIN not in sys.path:
    sys.path.insert(0, BRAIN)

DAY, YEAR = 1200, 336
KINDS = ("judged", "unknown", "no check", "no word", "open")
# action -> the fields of its answer that say what it did: all of them there, and all 0 or empty: it changed nothing
EMPTY = {"bed_rest": ("sent",), "hospital_burrow": ("added", "released"), "join_levels": ("widened",), "muster_stay": ("stay",),
         "recreation": ("added", "released"), "smooth_tidy": ("back", "dropped", "forgot"), "retire_water_zones": ("removed",)}


def changed_nothing(a: dict, r: dict) -> bool:
    keys = EMPTY.get(a.get("type"))
    return bool(keys) and all(k in r and not r[k] for k in keys)


def _rows(path: Path):
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    yield d
    except OSError:
        return


def _parts(folder: Path, name: str) -> list[Path]:
    """The rotated parts first, the oldest of them first."""
    old = sorted(folder.glob(f"{name}.*.jsonl"), key=lambda p: -int(p.name.split(".")[-2]) if p.name.split(".")[-2].isdigit() else 0)
    return old + [folder / f"{name}.jsonl"]


def share(folder: Path) -> dict:
    """{kind: Counter of action types} of one fort."""
    import effects
    from effect_ledger import _target
    by = effects.by_action(effects.load())
    ends, last = defaultdict(list), 0
    for p in _parts(folder, "effects"):
        for d in _rows(p):
            if d.get("kind") == "effect":
                ends[d.get("action")].append(d)
            if isinstance(d.get("day"), int):
                last = max(last, d["day"])
    out = {k: Counter() for k in KINDS}
    for p in _parts(folder, "journal"):
        for d in _rows(p):
            a, r, at = d.get("action"), d.get("result"), d.get("date")
            if d.get("kind") != "decision" or not all(isinstance(x, dict) for x in (a, r, at)) or r.get("ok") is not True or a.get("dry_run") \
                    or r.get("nothing_to_do") or r.get("waiting") or a.get("type") in effects.LOOKS or changed_nothing(a, r):
                continue
            day, t = at["year"] * YEAR + int(at["tick"]) // DAY, _target(a)[:400]
            hits = [q for q in ends[a["type"]] if str(q.get("target")).startswith(t) and q["at"] <= day <= q["day"]]
            fit = effects.chosen(by.get(a["type"], []), a, r, d.get("rule"))
            if hits:
                kind = "judged" if any(q["verdict"] != "unknown" for q in hits) else "unknown"
            elif not fit:
                kind = "no check"
            else:
                kind = "open" if day + 2 * max(e["within_days"] for _, e, _ in fit) + 7 >= last else "no word"
            out[kind][a["type"]] += 1
    return out


def percent(c: dict) -> float | None:
    n = sum(sum(c[k].values()) for k in KINDS if k != "open")
    return round(100.0 * sum(c["judged"].values()) / n, 1) if n else None


def forts(paths) -> list[Path]:
    out: list[Path] = []
    for p in map(Path, paths):
        out += [p] if (p / "effects.jsonl").exists() else sorted({q.parent for q in p.rglob("effects.jsonl")})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--least", type=int, default=20, help="a run with fewer actions is not listed alone")
    ap.add_argument("--json")
    o = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    total, rows = {k: Counter() for k in KINDS}, {}
    for f in forts(o.paths):
        c = share(f)
        for k in KINDS:
            total[k] += c[k]
        if sum(sum(v.values()) for v in c.values()) >= o.least:
            rows[str(f)] = c
    if percent(total) is None:
        print("no journal with an effect ledger beside it")
        return 2
    for name, c in [*rows.items(), ("all", total)]:
        print(f"{percent(c)}% judged  " + ", ".join(f"{k} {sum(c[k].values())}" for k in KINDS) + f"  {name[-70:]}")
    for k in ("no check", "unknown", "no word"):
        print(f"{k}: " + (", ".join(f"{t} {n}" for t, n in total[k].most_common(30)) or "none"))
    if o.json:
        Path(o.json).write_text(json.dumps({n: {"judged_percent": percent(c), **{k: dict(c[k]) for k in KINDS}} for n, c in [*rows.items(), ("all", total)]},
                                           indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
