"""The first year of a fort type as it was really played, season by season, beside the model's (0.116).

    python tools/type_played.py <run folder> [<run folder> ...]                 the scene `found`, one folder a type (scn-<day><time>-<id>)
    python tools/type_played.py --model <run folder> [...]                      and what tools/type_years.py plays for the same types

Read from the run's own files: states/<year>-<season>.json (the report at a season's first day), journal.jsonl and the older journal.N.jsonl
(what the AI asked and the game took) and firsts-watch.jsonl (beds, stores, soldiers and open levels, looked at once a day). Same words as type_years.season, so the
two can be compared. `ready` is the day planner_growth.first_basics would first have said yes (the hall counts from its furnishing on).
What it can't show: a change of plan that nobody noted, and anything between two looks."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.append(str(HERE))
import type_years as TY  # noqa: E402

TICKS, YEAR = 1200, 336
ENDS = {"spring": 85, "summer": 169, "autumn": 253, "winter": 337}          # the first day after each season
NEXT = {"spring": (0, "summer"), "summer": (0, "autumn"), "autumn": (0, "winter"), "winter": (1, "spring")}


def _n(v) -> int:
    return v if type(v) is int else 0


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _rows(path: Path) -> list:
    out = []
    for line in () if not path.is_file() else path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:                       # (the last line of a game that was closed)
            continue
    return out


def read(folder) -> dict:
    """{"type", "asked": [(day, action, answer)], "watch": [(day, people, row)], "states": {season: report}} of one run."""
    folder = Path(folder)
    fort = next((p for p in sorted((folder / "forts").glob("*")) if (p / "journal.jsonl").is_file()), None)
    if fort is None:
        raise ValueError("no fort's journal in it")
    # (0.119) a long game turns its journal over: journal.3.jsonl is older than journal.2.jsonl. The newest alone showed year 4 as year 1
    old = sorted((p for p in fort.glob("journal.*.jsonl") if p.name.split(".")[1].isdigit()), key=lambda p: -int(p.name.split(".")[1]))
    journal = [x for p in (*old, fort / "journal.old.jsonl", fort / "journal.jsonl") for x in _rows(p) if isinstance(x, dict)]
    asked = [x for x in journal if x.get("kind") == "decision" and isinstance(x.get("date"), dict)]
    if not asked:
        raise ValueError("its journal holds no decision")
    first = min(x["date"]["year"] for x in asked)
    day = lambda d: d["tick"] // TICKS + 1 + YEAR * (d["year"] - first)          # noqa: E731
    states = {}
    for season, (later, name) in NEXT.items():
        p = fort / "states" / f"{first + later}-{name}.json"
        if p.is_file():
            try:
                states[season] = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:                   # (cut off: that season is told as missing)
                continue
    return {"type": next((x.get("preset") for x in journal if x.get("kind") == "preset"), None) or folder.name,
            "asked": [(day(x["date"]), _d(x.get("action")), _d(x.get("result"))) for x in asked],
            "watch": [(x["tick"] // TICKS + 1 - YEAR * first, _n(x.get("pop")), _d(x.get("f"))) for x in _rows(folder / "firsts-watch.jsonl")
                      if isinstance(_d(x).get("f"), dict) and type(x.get("tick")) is int], "states": states}


def levels(run: dict) -> list:
    """[{"kind", "asked", "tiles", "dug", "stands", "what"}]: each level's day of asking, of its last tile and of leaving the list."""
    out, was = [{"kind": a.get("kind"), "asked": d, "tiles": _n(r.get("tiles")), "dug": None, "stands": None, "what": a} for d, a, r in run["asked"]
                if a.get("type") == "start_project" and r.get("ok")], Counter()
    for day, _pop, f in run["watch"]:
        now = Counter(tuple(x) for x in f.get("levels") or [])
        for (kind, phase), n in (now - was).items():
            if phase != "dig":
                for q in [q for q in out if q["kind"] == kind and q["dug"] is None and q["asked"] <= day][:n]:
                    q["dug"] = day
        for (kind, phase), n in (was - now).items():
            if phase == "furnish":
                for q in [q for q in out if q["kind"] == kind and q["dug"] is not None and q["stands"] is None][:n]:
                    q["stands"] = day
        was = now
    return out


def ready(run: dict, beds_under_way: bool = False) -> int | None:
    """The day first_basics would first have said yes; `beds_under_way`: a bed level that is dug and being furnished counts with all its beds."""
    from planner_core import PLANNER_CONFIG as C
    halls = [q["dug"] for q in levels(run) if q["kind"] == "dining" and q["dug"]]
    lv = [q for q in levels(run) if q["kind"] == "bedrooms"]
    for day, pop, f in run["watch"]:
        beds = _n(f.get("bed_n"))
        if beds_under_way and any(q["dug"] and q["dug"] <= day and (q["stands"] is None or q["stands"] > day) for q in lv):
            beds = pop
        if (f.get("shops") and halls and day >= min(halls) and beds >= pop and (f.get("food") or 0) >= C["character_piety_food_per_dwarf"]
                and (f.get("drink") or 0) >= max(C["character_piety_drink_per_dwarf"], C["urgent_drink_per_dwarf"])):
            return day
    return None


def season(run: dict, name: str) -> dict:
    """As type_years.season: {"stands", "does", "counts"} at the end of a season."""
    s, end = run["states"][name], ENDS[name]
    b, m = _d(s.get("buildings")), _d(s.get("military"))
    zones, other, soc = _d(b.get("zones")), _d(b.get("other")), _d(s.get("society"))
    benches = Counter({**_d(b.get("workshops")), **_d(b.get("furnaces"))})
    built = [q for q in levels(run) if q["dug"] and q["dug"] < end and q["kind"] not in TY.OF_ALL]
    stands = {q["kind"] for q in built if q["stands"] and q["stands"] < end or q["kind"] == "barracks"}
    stands |= {"a " + TY.BENCH.get(k, k) for k in benches} | {"a second " + TY.BENCH.get(k, k) for k, n in benches.items() if n > 1}
    for q in levels(run):
        if q["dug"] and q["dug"] < end and q["kind"] == "dining" and _n(zones.get("DiningHall")):
            stands.add(f"{_d(q['what'].get('style')).get('hall') or 'plain'} hall")
        if q["stands"] and q["stands"] < end and q["kind"] == "storage":
            stands |= {"stores"} | ({"stores with rooms to spare"} if len(q["what"].get("piles") or []) > 6 else set())
    stands |= {"big fields"} if _n(_d(s.get("farms")).get("tiles")) >= 60 else set()
    words = TY.seen([(a.get("type"), json.dumps(a)) for d, a, r in run["asked"] if d < end and r.get("ok")])
    does = words["arms"] | words["lives"] | (words["builds"] & {"ore veins", "search tunnels"})
    if _d(b.get("deep_depot")).get("depot") == "built":        # (ai-builder-wagonroad: none, building, built; another may stand above)
        does |= {"a depot under the ground"}
    look = next((f for d, _p, f in reversed(run["watch"]) if d < end), {})
    most = max([_n(f.get("goods_n")) for d, _p, f in run["watch"] if d < end] or [0])
    does |= {w for w, least in (("goods to sell", 1), ("many goods to sell", 40)) if most >= least}
    animals, kinds = _d(soc.get("animals")), _d(b.get("trap_kinds"))
    return {"stands": stands, "does": does, "counts": {
        "people": _n(_d(s.get("dwarves")).get("total")), "soldiers": sum(_n(q.get("members")) for q in m.get("squads") or [] if not q.get("training")),
        "drilling": _n(_d(_d(_d(s.get("soldiers")).get("doing")).get("training")).get("n")) if isinstance(_d(s.get("soldiers")).get("doing"), dict) else 0,
        "beds": _n(other.get("Bed")), "shops": sum(benches.values()), "traps": sum(_n(v) for k, v in kinds.items() if k != "Lever"),
        "goods": _n(look.get("goods_n")), "fields": _n(_d(s.get("farms")).get("tiles")), "war animals": _n(animals.get("war_trained")),
        "pastures": _n(soc.get("pastures")), "tame": _n(_d(s.get("herd")).get("tame")), "drink": look.get("drink"), "food": look.get("food"),
        "unhappy": sum(_n(_d(_d(s.get("dwarves")).get("stress")).get(k)) for k in ("unhappy", "very_unhappy", "miserable")), "wealth": _n(s.get("wealth")),
        "sold": _n(_d(s.get("trade_visits")).get("traded")), "bought": _n(_d(s.get("trade_visits")).get("bought")),
        "taken in": _n(_d(_d(s.get("guests")).get("residents")).get("n"))}}


def show(runs: dict) -> str:
    out = []
    for k in ENDS:
        rows = {n: season(r, k) for n, r in runs.items() if k in r["states"]}
        if not rows:
            continue
        common = {p: set.intersection(*(r[p] for r in rows.values())) for p in ("stands", "does")}
        cols = list(next(iter(rows.values()))["counts"])
        short = [n for n in runs if n not in rows]
        out += ["", f"## End of {k}, played" + (f" (no report of {', '.join(short)})" if short else ""), f"All{f' {len(rows)} read' if short else ''}: {', '.join(sorted(common['stands'])) or '-'}; {', '.join(sorted(common['does'])) or '-'}", "",
                "| type | besides, stands | besides, does | " + " | ".join(cols) + " |", "|---" * (len(cols) + 3) + "|"]
        out += [f"| {n} | {', '.join(sorted(r['stands'] - common['stands'])) or '-'} | {', '.join(sorted(r['does'] - common['does'])) or '-'} | "
                + " | ".join(str(r["counts"][c]) for c in cols) + " |" for n, r in rows.items()]
        out.append("\nApart: " + "; ".join(f"{a} / {b}: {n} ({', '.join(sorted(TY.differ(rows[a], rows[b])))})" for n, a, b in
                                           sorted((len(TY.differ(rows[a], rows[b])), a, b) for a, b in TY.combinations(rows, 2))[:3]))
    out += ["", "## The levels: day asked, tiles, day dug, day off the list", ""]
    for n, r in runs.items():
        out.append(f"{n}: " + "; ".join(f"{q['kind']}{' (' + ', '.join(q['what']['shops']) + ')' if q['what'].get('shops') else ''} {q['asked']}, {q['tiles']}, "
                                        f"{q['dug'] or '-'}, {q['stands'] or '-'}" for q in levels(r)))
        out.append(f"   what it needs to live was there: day {ready(r)}; with a dug bed level counted: day {ready(r, True)}")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--model", action="store_true")
    a = ap.parse_args(argv)
    runs, bad = {}, []
    for folder in a.runs:                        # (one broken folder never costs the others; two of one type both stay)
        try:
            r = read(folder)
            show({"x": r})
        except Exception as e:  # noqa: BLE001
            bad.append(f"{folder}: not read ({type(e).__name__}: {str(e)[:120]})")
            continue
        runs[r["type"] if r["type"] not in runs else f"{r['type']} {Path(folder).name}"] = r
    for x in bad:
        print(x)
    if not runs:
        return 1
    print(show(runs))
    if a.model:
        print("\n# The model\n" + TY.seasons(TY.play(1, [n for n in runs if n in TY.PR.presets()], 2)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
