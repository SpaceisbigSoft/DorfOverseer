"""The ruler's menu over saved reports: what a fort would be offered, and how often there is a real choice.

    python tools/ruler_menu.py <folder with */states/*.json and memory.json> [--last | --promises] [--since 251]
                               [--militarism 124] [--cfg ruler_works_rows=9]

--last: the newest report of each fort, row by row, planned with the fort's own memory; "may begin" is
ruler_lease.can_open. Without it: over all the reports (a cold memory with the fort's culture and map plan,
as in tools/ruler_levers.py), how many rows could begin, and how many of the calm reports with 20+ dwarves
held two different ones. --promises: each row that could begin, and how long the fort took to reach the row's
own target by its own rules, with no lease (seasonal reports: good to about 84 days). Reads only; no game.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
os.environ.setdefault("DFAI_LOG_DIR", tempfile.mkdtemp(prefix="ruler-menu-"))
os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")


def own_memory(path):
    """The fort's whole memory from the copy beside its reports: true for its newest report only."""
    import memstore
    from ruler_levers import read
    return memstore._from_texts({k: v for k, v in read(Path(path).parent.parent / "memory.json")["kinds"].items()
                                 if k in memstore.KINDS and isinstance(v, str)})[0]


def look(path, cfg, whole=False, militarism=None):
    import planner
    import ruler_catalog as cat
    import ruler_gate as gate
    import ruler_lease as lease
    from digest import normalize
    from planner_core import abs_tick
    from ruler_levers import own_culture, read
    report = read(path)
    if militarism is not None:
        report["settings"]["traits"]["militarism"] = militarism
    with gate._clock():
        m, s = own_memory(path) if whole else gate._memory(own_culture(path)), normalize(report)
        if not whole and not m.missions_seen.get("missions_back"):        # (0.118) a cold memory knew no trip home: no row in 160 reports
            n = ((s.get("missions") or {}).get("reports") or {}).get("n")
            m.missions_seen["missions_back"] = n if type(n) is int and n > 0 else 0
        planner.note_cycle(s, m)
        book, c = lease.book({}), {**planner.PLANNER_CONFIG, **cat.RULER_CONFIG, **cfg}
        rows = cat.menu(s, m, book, c)
        return {"s": s, "rows": rows, "danger": cat.slice_(s, m, book, c).get("danger", ""), "decrees": cat.decrees(
                    s, m, c, ("name_hall", "name_squad")),
                "may": {r["id"] for r in rows if lease.can_open(book, r, abs_tick(s), c)[0]}}


def free_place(s) -> bool:
    pr = s["projects"]
    return len(pr.get("open") or []) < (pr.get("max_open") or 2)


def last(files, cfg, militarism):
    for fort in dict.fromkeys(f.parent.parent for f in files):
        x = look(max((f for f in files if f.parent.parent == fort), key=when), cfg, True, militarism)
        s, d = x["s"], x["s"]["date"]
        print(f"\n{fort.name}: {d['season']} {d['year']}, {s['dwarves']['total']} dwarves; "
              f"{'a place free' if free_place(s) else 'both places taken'}; now {x['danger'] or 'calm'}")
        for r in x["rows"]:
            print(f"  {'may begin' if r['id'] in x['may'] else 'waits    '} | {r['id']} | {r['title']} | {r['measure']} {r['now_value']} -> "
                  f"{r['target']} in {r['deadline_days']} days | {r['why_now']} | {'; '.join(r['blockers'])}")
        print("  decrees: " + "; ".join(r["title"] for r in x["decrees"]))


def promises(files, cfg, militarism):
    """How soon each promised number came true without a lease; once per rise (reports with the same target count once)."""
    import statistics as st
    import ruler_facts
    from planner_core import abs_tick
    out = {}
    for fort in dict.fromkeys(f.parent.parent for f in files):
        seen = [look(f, cfg, False, militarism) for f in files if f.parent.parent == fort]
        done = set()
        for i, x in enumerate(seen):
            for r in x["rows"]:
                key = (r["id"], r["target"] if r["target"] > r["now_value"] else i)
                if r["id"] not in x["may"] or key in done:
                    continue
                done.add(key)
                up, day = r["target"] > r["now_value"], None
                for y in seen[i + 1:]:
                    v = ruler_facts.value(y["s"], r["measure"], None)
                    if v is not None and (v >= r["target"] if up else v <= r["target"]):
                        day = (abs_tick(y["s"]) - abs_tick(x["s"])) / 1200
                        break
                left = (abs_tick(seen[-1]["s"]) - abs_tick(x["s"])) / 1200
                out.setdefault(r["kind"], []).append((day, left, r["deadline_days"]))
    print("kind | promises | come true at all | median day (quarters) of those | in time, of those whose deadline fell in the run")
    for k, v in out.items():
        got = sorted(x[0] for x in v if x[0] is not None)
        known = [x for x in v if x[1] >= x[2] or x[0] is not None and x[0] <= x[2]]
        q = f"{st.median(got):.0f} ({got[len(got) // 4]:.0f}-{got[3 * len(got) // 4]:.0f})" if got else "-"
        print(k, len(v), len(got), q, f"{sum(x[0] is not None and x[0] <= x[2] for x in known)}/{len(known)}", sep=" | ")


def when(path):
    y, season = path.stem.split("-")
    return int(y), ("spring", "summer", "autumn", "winter").index(season)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--last", action="store_true")
    ap.add_argument("--promises", action="store_true")
    ap.add_argument("--since", type=int, default=0)
    ap.add_argument("--militarism", type=int)
    ap.add_argument("--cfg", action="append", default=[])
    a = ap.parse_args()
    cfg = {k: int(v) if v.lstrip("-").isdigit() else v for k, v in (x.split("=", 1) for x in a.cfg)}
    files = sorted((p for p in Path(a.folder).rglob("states/*.json") if when(p)[0] >= a.since), key=lambda p: (str(p.parent), when(p)))
    if a.last:
        return last(files, cfg, a.militarism)
    if a.promises:
        return promises(files, cfg, a.militarism)
    import ruler_works as works
    from planner_core import PLANNER_CONFIG, young_fort
    n, offered, blocks, peril, by_fort = Counter(), Counter(), Counter(), Counter(), {}
    for f in files:
        x = look(f, cfg, False, a.militarism)
        s = x["s"]
        if (s["dwarves"].get("total") or 0) < 20 or young_fort(s, PLANNER_CONFIG):
            n["small or young"] += 1
            continue
        if x["danger"]:
            n["not calm"] += 1
            peril[x["danger"][:60]] += 1
            continue
        kinds = {r["kind"] for r in x["rows"] if r["id"] in x["may"]}
        halls = kinds & {"temple", "jail", "archery", "library", "tavern", "dining", "bedrooms"}
        n["calm, 20+"] += 1
        for k in (1, 2, 3):
            n[f"rows of {k}+ kinds"] += len(kinds) >= k
        n["two halls"] += len(halls) >= 2
        n["two kinds, the fort's own place free"] += len(kinds) >= 2 and free_place(s)
        n["two kinds, great works aside"] += len(kinds - set(works.KINDS)) >= 2
        offered.update(kinds)
        by_fort.setdefault(f.parent.parent.name, []).append(f"{f.stem}:{len(kinds)}")
        for r in x["rows"]:
            if r["id"] not in x["may"]:
                blocks[(r["kind"], (r["blockers"] or ["?"])[0])] += 1
    print(len(files), "reports", dict(n))
    print("could begin:", dict(offered.most_common()))
    print("not calm:", peril.most_common(8))
    for k, v in blocks.most_common(16):
        print("  waits:", *k, v)
    for k, v in by_fort.items():
        print(k, " ".join(v))


if __name__ == "__main__":
    main()
