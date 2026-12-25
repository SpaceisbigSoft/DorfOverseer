"""(0.112, 5.7) What the squads' odds were worth: every squad order of a fort's journals beside what came of it.

    python tools/fight_odds.py FOLDER [FOLDER ...] [--rows]

FOLDER holds journal*.jsonl (a fort's, or its night's copy). A fight: the kill orders the game took whose enemies overlap,
no more than REST days apart. Judged: the odds in the order's own reason ("5.1x"), the best said for it. Outcome, from
the death events: won (half the enemies or more killed by the fort's own, and more than it lost), lost (more of the fort
killed by those enemies than enemies died), else nothing (they went away, or the squad was called back). A fort of before
0.109.3 has no `fight_record` lines: these are its records all the same. Reads only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DAY, YEAR, REST = 1200, 403200, 3
ODDS = re.compile(r"(\d+(?:\.\d+)?)x(?![\w])")
BANDS = ((2.0, "2x or better"), (1.0, "1x to 2x"), (0.0, "under 1x"))


def rows(folder: Path):
    """The journal's lines in the order they happened, by the game's date (the rotation's numbers go backwards)."""
    out = []
    for f in folder.glob("journal*.jsonl"):
        for line in f.open(encoding="utf-8", errors="replace"):
            if "squad_orders" not in line and '"death"' not in line and '"fight_record"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue                         # (a line cut by the rotation)
            e = r.get("event") if isinstance(r.get("event"), dict) else None
            d = e or r.get("date")
            if isinstance(d, dict) and isinstance(d.get("year"), int) and isinstance(d.get("tick"), int):
                out.append((d["year"] * YEAR + d["tick"], e is not None, r))
    out.sort(key=lambda x: x[:2])
    return out


def judged(reason: str) -> float | None:
    """The odds an order was given at: the first "N.Nx" that is no bar ("about even odds (1x)", "at least 1.25x")."""
    text = re.sub(r"\((?:about even odds|clearly good odds)[^)]*\)|(?:at least|from|under|bar)\s+\d+(?:\.\d+)?x", "", str(reason))
    m = ODDS.search(text)
    return float(m.group(1)) if m else None


def fights(folder: Path) -> list[dict]:
    open_, done = [], []
    for t, _e, r in rows(folder):
        for f in [f for f in open_ if t - f["on"] > REST * DAY]:
            open_.remove(f)
            done.append(f)
        a, e = r.get("action"), r.get("event")
        if isinstance(a, dict) and a.get("type") == "squad_orders" and a.get("kill") and (r.get("result") or {}).get("ok") is True:
            kill = {i for i in a["kill"] if isinstance(i, int)}
            f = next((f for f in open_ if f["ids"] & kill), None)
            if f is None:
                f = {"t": t, "ids": set(), "sq": set(), "odds": None, "dead": set(), "by_fort": 0, "lost": 0, "names": {}, "why": r.get("reason")}
                open_.append(f)
            f["ids"] |= kill
            f["sq"].add(a.get("squad_id"))
            f["on"] = t
            o = judged(r.get("reason"))
            if o is not None:
                f["odds"] = max(o, f["odds"] or 0)
        elif isinstance(e, dict) and e.get("kind") == "death" and not e.get("again"):
            for f in open_:
                if e.get("unit_id") in f["ids"] and e["unit_id"] not in f["dead"]:
                    f["dead"].add(e["unit_id"])
                    f["by_fort"] += e.get("killer_kind") == "citizen"
                    f["names"][e.get("name")] = f["names"].get(e.get("name"), 0) + 1
                    f["on"] = max(f["on"], t)
                elif e.get("killer_id") in f["ids"] and not e.get("animal") and not e.get("hostile"):
                    f["lost"] += 1
    done += open_
    for f in done:
        n = len(f["ids"])
        f["won"] = True if f["by_fort"] * 2 >= n and f["by_fort"] > f["lost"] else False if f["lost"] > len(f["dead"]) else None
    return sorted(done, key=lambda f: f["t"])


def table(all_: list[dict]) -> list[dict]:
    out = []
    for lo, name in BANDS:
        hi = min((b for b, _n in BANDS if b > lo), default=1e9)
        fs = [f for f in all_ if f["odds"] is not None and lo <= f["odds"] < hi]
        out.append({"band": name, "fights": len(fs), "won": sum(f["won"] is True for f in fs), "lost": sum(f["won"] is False for f in fs),
                    "nothing": sum(f["won"] is None for f in fs), "killed": sum(f["by_fort"] for f in fs), "our_dead": sum(f["lost"] for f in fs)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--rows", action="store_true", help="a line a fight")
    a = ap.parse_args(argv)
    every = []
    for d in a.folders:
        fs = fights(Path(d))
        every += fs
        for f in fs if a.rows else ():
            print(f"{Path(d).name} y{f['t'] // YEAR} {f['odds'] or '?'}x, {len(f['sq'])} squad(s) at {len(f['ids'])}: {f['by_fort']} killed by the fort, "
                  f"{len(f['dead'])} dead, {f['lost']} of ours: {'won' if f['won'] else 'LOST' if f['won'] is False else '-'} "
                  f"{'; '.join(map(str, list(f['names'])[:3]))}")
    for r in table(every):
        print("{band:14} {fights:4} fights: {won} won, {lost} lost, {nothing} nothing; {killed} killed, {our_dead} of ours dead".format(**r))
    n = sum(f["odds"] is None for f in every)
    print(f"{len(every)} fights, {n} without odds in their order")
    return 0


if __name__ == "__main__":
    sys.exit(main())
