"""(0.112) Every caravan of a fort's journals as a row: came, reached the depot, hauled, sold and bought, left, or why
nothing was traded. Reads journal*.jsonl only.

    python tools/caravan_rows.py <fort folder> [<fort folder> ...] [--sum]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DAY, MONTH = 1200, 33600
CAME = re.compile(r"^(?:An? )?(.*?)\s*caravan from (.+?) has arrived\.(?:\s+Overall trade sentiments are ([^.]+))?")


def when(t) -> str:
    return "-" if not isinstance(t, int) else f"{t % 403200 // MONTH + 1:02d}-{t % MONTH // DAY + 1:02d}"


def rows(folder) -> list[dict]:
    lines = []
    for p in sorted(Path(folder).glob("journal*.jsonl")):
        for ln in p.open(encoding="utf-8", errors="replace"):
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if isinstance(d, dict):
                lines.append(d)
    lines.sort(key=lambda d: str(d.get("time") or ""))
    out, year = [], None
    for d in lines:
        date = d["date"] if isinstance(d.get("date"), dict) else {}
        year, t = date.get("year") or year, date.get("tick")
        if d.get("kind") == "event":
            e = d.get("event") if isinstance(d.get("event"), dict) else {}
            text, m = str(e.get("text") or ""), CAME.match(str(e.get("text") or ""))
            if m:
                out.append({"year": e.get("year") or year, "came": e.get("tick"), "who": (m[1] or "own").strip(), "from": m[2],
                            "feel": m[3], "hauled": 0, "opened": 0, "deal": None, "why": None, "depot": None, "leave": None, "gone": None})
            elif out and "leaving soon" in text:
                out[-1]["leave"] = e.get("tick")
            elif out and "have embarked" in text:
                out[-1]["gone"] = e.get("tick")
            continue
        if not out or d.get("kind") != "decision":
            continue
        v, r = out[-1], d.get("result") if isinstance(d.get("result"), dict) else {}
        kind = d["action"].get("type") if isinstance(d.get("action"), dict) else None
        if v["depot"] is None and "is at the depot" in str(d.get("reason") or ""):
            v["depot"] = t
        if kind == "bring_goods":
            v["hauled"] += r.get("items") or 0
        elif kind == "open_trade":
            v["opened"] += 1
        elif kind == "trade_deal" and not (v["deal"] or {}).get("traded"):
            if r.get("traded"):
                v["deal"], v["why"] = r, None
            else:
                v["why"] = r.get("error") or f"refused ({r.get('answer')})"
    for v in out:
        if not v["deal"] and not v["why"]:
            v["why"] = "never at the depot" if v["depot"] is None else "the screen was not opened" if not v["opened"] else "no offer made"
    return out


def main(argv: list[str]) -> int:
    folders, total, n = [a for a in argv if not a.startswith("--")], 0, 0
    if not folders:
        print(__doc__)
        return 2
    for f in folders:
        for v in rows(f):
            deal, n = v["deal"] or {}, n + 1
            total += deal.get("buy_value") or 0
            if "--sum" in argv:
                continue
            what = f"bought {deal.get('buy_value')} for {deal.get('give_value')} ({deal.get('given')} goods)" if v["deal"] else f"NOTHING: {v['why']}"
            print(f"{Path(f).name} {v['year']} {when(v['came'])} {v['who']:<6} [{v['feel']}] depot {when(v['depot'])} hauled {v['hauled']:>3} "
                  f"{what}; leaving {when(v['leave'])} gone {when(v['gone'])}")
    print(f"{n} caravans, {total} bought, {round(total / n) if n else 0} each")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
