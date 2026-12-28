"""Throwaway probe for docs/ruler-catalog.md: what the forts really finished.

    python tools/ruler_finished.py <folder with */states/*.json and journal*.jsonl> [--since 251]

--since: only the building work begun from that game year on (a fort begun under an older version).
What an older save undid is left out: the journal goes on through a reload, and the project ids are given again.

Building work: every project's start (the report's registry, or the journal's
start_project) and end (the journal's finish_project / cancel_project). "finished"
means the bridge took the finish; a hall finished with pieces given up counts too
(given_up says how many).
Everything else: episodes in the season reports. One opens at the first report whose
number is under its line, closes at the first where the line is met; so a duration is
good to about a season (84 days). held = the line was still met a report later.
Reads only.
"""

from __future__ import annotations

import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

DAY, YEAR = 1200, 403200


def d(x):
    return x if isinstance(x, dict) else {}


def li(x):
    return x if isinstance(x, list) else []


def tk(x):
    return x["year"] * YEAR + x["tick"] if "year" in d(x) and "tick" in d(x) else None


def g(s, *path):
    for k in path:
        s = d(s).get(k)
    return s


def n(s, *path):
    v = g(s, *path)
    return v if isinstance(v, (int, float)) else 0


def forts(root):
    for run in sorted(Path(root).rglob("states")):
        if not run.is_dir():
            continue
        name = next(p for p in reversed(run.parts) if p.startswith("DF-AI"))
        states = sorted((json.loads(p.read_text(encoding="utf-8")) for p in run.glob("*.json")),
                        key=lambda s: tk(s["date"]))
        rows, last = [], None
        for j in ("journal.4.jsonl", "journal.3.jsonl", "journal.2.jsonl", "journal.1.jsonl", "journal.jsonl"):
            f = run.parent / j
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines() if f.is_file() else ():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = tk(r.get("date")) if isinstance(r, dict) else None
                if t is not None:
                    if last is not None and t < last - DAY:           # an older save was loaded: the days since are undone
                        rows = [x for x in rows if (tk(x.get("date")) or 0) <= t]
                    last = t
                if isinstance(r, dict):
                    rows.append(r)
        yield name, states, rows


def soldiers(s):
    return n(s, "military", "soldiers")


def loc(s, t):
    return [x for x in li(g(s, "locations", "list")) if d(x).get("type") == t]


def kit(s, piece):
    k = d(g(s, "military", "gear", "kit", piece))
    return (k.get("given") or 0) / k["entries"] if k.get("entries") else 1.0


def inside(s):
    """What lies in the hospital's chests; `short` and DF's own count take a thing as there once its carrying job is made."""
    h = d(g(s, "supplies", "hospital"))
    return n(h, "thread") >= 2 and n(h, "cloth") >= 2 and n(h, "soap") >= 5


# name: (asked at all?, met?)  each read from one report
LINES = {
    "a room for every adult (homes.adults_roomless = 0)":
        (lambda s: n(s, "dwarves", "total") >= 10, lambda s: n(s, "homes", "adults_roomless") == 0),
    "weapons for all soldiers (squads.power.armed)":
        (lambda s: soldiers(s) >= 5, lambda s: sum(n(q, "power", "armed") for q in li(g(s, "military", "squads"))) >= soldiers(s)),
    "body armour given to 9 of 10 soldiers (gear.kit.body)":
        (lambda s: soldiers(s) >= 5, lambda s: kit(s, "body") >= .9),
    "boots given to 9 of 10 soldiers (gear.kit.boots)":
        (lambda s: soldiers(s) >= 5, lambda s: kit(s, "boots") >= .9),
    "gauntlets given to 9 of 10 (gear.kit.gloves)":
        (lambda s: soldiers(s) >= 5, lambda s: kit(s, "gloves") >= .9),
    "armour worn by 9 of 10 (squads.power.armored)":
        (lambda s: soldiers(s) >= 5, lambda s: sum(n(q, "power", "armored") for q in li(g(s, "military", "squads"))) >= .9 * soldiers(s)),
    "250 bolts for a crossbow squad (gear.bolts)":
        (lambda s: n(s, "military", "gear", "ranged_places") > 0, lambda s: n(s, "military", "gear", "bolts") >= 250),
    "a quiver carried by each archer (gear.quivers_carried)":
        (lambda s: n(s, "military", "gear", "ranged_places") > 0,
         lambda s: n(s, "military", "gear", "quivers_carried") >= n(s, "military", "gear", "ranged_places")),
    "at most 1 in 10 barefoot (needs.clothing.without.shoes)":
        (lambda s: n(s, "dwarves", "total") >= 20,
         lambda s: n(s, "needs", "clothing", "without", "shoes") <= .1 * n(s, "dwarves", "total")),
    "a made artifact on display (artifacts.counts.displayed)":
        (lambda s: n(s, "artifacts", "counts", "mine") > 0, lambda s: n(s, "artifacts", "counts", "displayed") > 0),
    "nobles' rooms (noble_rooms.nobles empty)":
        (lambda s: n(s, "dwarves", "total") >= 7 and s["date"]["year"] * 4 > 0, lambda s: not li(g(s, "noble_rooms", "nobles"))),
    "hospital stocked, all but plaster (locations short)":
        (lambda s: bool(loc(s, "HOSPITAL")), lambda s: all(set(li(x.get("short"))) <= {"powder"} for x in loc(s, "HOSPITAL"))),
    "hospital stocked whole":
        (lambda s: bool(loc(s, "HOSPITAL")), lambda s: all(not li(x.get("short")) for x in loc(s, "HOSPITAL"))),
    "hospital's thread, cloth and soap really inside (supplies.hospital)":
        (lambda s: len(loc(s, "HOSPITAL")) == 1, inside),
    "...and its plaster":
        (lambda s: len(loc(s, "HOSPITAL")) == 1, lambda s: inside(s) and n(s, "supplies", "hospital", "plaster") >= 5),
    "half the feeder piles linked (pile_links.feeders.linked)":
        (lambda s: len(li(g(s, "pile_links", "feeders"))) >= 4,
         lambda s: sum(bool(f.get("linked")) for f in g(s, "pile_links", "feeders")) * 2 >= len(g(s, "pile_links", "feeders"))),
    "hauling backlog under 10 old jobs (hauling.backlog.old)":
        (lambda s: n(s, "dwarves", "total") >= 20, lambda s: n(s, "hauling", "backlog", "old") < 10),
    "a landmark built (landmarks.list)":
        (lambda s: n(s, "dwarves", "total") >= 20, lambda s: any(d(x).get("status") == "built" for x in li(g(s, "landmarks", "list")))),
    "a second forge (workshops.MetalsmithsForge)":
        (lambda s: n(s, "dwarves", "total") >= 50, lambda s: n(s, "buildings", "workshops", "MetalsmithsForge") >= 2),
    "three craftsdwarf shops (workshops.Craftsdwarfs)":
        (lambda s: n(s, "dwarves", "total") >= 50, lambda s: n(s, "buildings", "workshops", "Craftsdwarfs") >= 3),
    "three wells (buildings.other.Well)":
        (lambda s: n(s, "dwarves", "total") >= 10, lambda s: n(s, "buildings", "other", "Well") >= 3),
    "a book of the fort's own (paper.writing.own)":
        (lambda s: bool(loc(s, "LIBRARY")), lambda s: n(s, "paper", "writing", "own") > 0),
    "a scholar at work (paper.writing.scholars)":
        (lambda s: bool(loc(s, "LIBRARY")), lambda s: n(s, "paper", "writing", "scholars") > 0),
}


def projects(name, states, rows):
    end = max([tk(s["date"]) for s in states] + [tk(r.get("date")) or 0 for r in rows])
    by = {}
    for s in states:
        for r in li(s.get("registry")) + li(g(s, "projects", "open")):
            p = by.setdefault(r["id"], {})
            p.update(kind=r["kind"], start=tk(r.get("started")))
    for r in rows:
        a, res, t = d(r.get("action")), d(r.get("result")), tk(r.get("date"))
        pid = a.get("project_id") or res.get("project_id")
        if r.get("kind") != "decision" or not res.get("ok") or t is None or pid is None:
            continue
        p = by.setdefault(pid, {})
        if a.get("type") == "start_project":
            p["kind"] = a["kind"]
            p.setdefault("start", t)
        elif a.get("type") == "furnish_project":
            p.setdefault("dug", t)
        elif a.get("type") == "finish_project":
            p["done"], p["gave"] = t, bool(a.get("give_up") or a.get("stalled") or a.get("decor_only"))
        elif a.get("type") == "cancel_project":
            p["cancel"] = t
    return [dict(p, fort=name, end=end) for p in by.values() if p.get("kind") and p.get("start")]


def q(x):
    if not x:
        return "-"
    x = sorted(x)
    lo, hi = (x[len(x) // 4], x[(3 * len(x)) // 4]) if len(x) > 3 else (x[0], x[-1])
    return f"{round(st.median(x))} ({round(lo)}-{round(hi)})"


def main(root, since=0):
    allp, ep, seen = [], defaultdict(list), Counter()
    met_reports = defaultdict(lambda: [0, 0])
    for name, states, rows in forts(root):
        allp += [p for p in projects(name, states, rows) if p["start"] >= since * YEAR]
        for line, (asked, met) in LINES.items():
            open_at = None
            for i, s in enumerate(states):
                if not asked(s):
                    continue
                met_reports[line][1] += 1
                met_reports[line][0] += bool(met(s))
                if met(s):
                    if open_at is not None:
                        held = i + 1 >= len(states) or bool(met(states[i + 1]))
                        ep[line].append((name, (tk(s["date"]) - open_at) / DAY, True, held))
                        open_at = None
                elif open_at is None:
                    open_at = tk(s["date"])
            if open_at is not None:
                ep[line].append((name, (tk(states[-1]["date"]) - open_at) / DAY, False, False))
        seen[name] = len(states)
    print(dict(seen))
    print("\nkind | started | finished (pieces given up) | cancelled | still open | forts | days start to finish: median "
          "(quarters) | days to dug out | finished within 84 | within 168")
    kinds = defaultdict(list)
    for p in allp:
        kinds[p["kind"]].append(p)
    for k, v in sorted(kinds.items()):
        fin = [p for p in v if "done" in p]
        days = [(p["done"] - p["start"]) / DAY for p in fin]
        known = [p for p in v if "done" in p or "cancel" in p or (p["end"] - p["start"]) / DAY > 168]
        print(k, len(v), f"{len(fin)} ({sum(p['gave'] for p in fin)})", len([p for p in v if "cancel" in p and "done" not in p]),
              len([p for p in v if "cancel" not in p and "done" not in p]), len({p["fort"] for p in fin}), q(days),
              q([(p["dug"] - p["start"]) / DAY for p in v if "dug" in p]),
              f"{sum(x <= 84 for x in days)}/{len(known)}", f"{sum(x <= 168 for x in days)}/{len(known)}", sep=" | ")
    print("\nline | reports where met | episodes | closed | held a report later | forts closed in | days open when closed | "
          "days open, never closed")
    for line in LINES:
        v = ep[line]
        c = [x for x in v if x[2]]
        print(line, "/".join(map(str, met_reports[line])), len(v), len(c), sum(x[3] for x in c), len({x[0] for x in c}),
              q([x[1] for x in c]), q([x[1] for x in v if not x[2]]), sep=" | ")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[sys.argv.index("--since") + 1]) if "--since" in sys.argv else 0)
