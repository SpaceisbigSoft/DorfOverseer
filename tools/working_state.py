"""(0.118, release 0.120) The plan's working state, line by line, from the logs of any runs: docs/release-plan.md, section 3.

    python tools/working_state.py <run folder> ...      a fort's logs, a bench run, a DF-AI folder, or a folder of these
        [--since 2026-12-24T22:00]                      only what was written since
        [--json out.json]

For each area: what is wanted, what these logs say, and one of
    holds             in every fort of them
    missed            in one fort at least (the worst is named)
    too little        nothing wrong seen, and not enough read to say it holds
    not in these logs something else shows it: which is said
Reads only. It never says more than the measures the packages keep (brain/effects) and the journals.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

YEAR = 336
DEATH_YEARS, DEATH_MAX = 24, 0.3        # fort-years before "under 0.3" is believed
SHARE_WATER = 95
RUN_GAP_MIN, RUN_HOURS = 20, 72         # so long without a line of the journal: the run was broken
HOLDS, MISSED, LITTLE, ELSEWHERE = "holds", "missed", "too little", "not in these logs"


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def journal(fort: dict, since=None) -> dict:
    """What the morning report doesn't keep: {"dug", "dug_days", "met", "hours"}."""
    import morning_read as M
    out = {"dug": 0, "dug_days": 0, "met": 0, "hours": 0.0}
    begun = last = None
    for d in M.jsonl(M.rotated(Path(fort["folder"]), "journal")):
        at = M.when(d.get("time"))
        if at is None or since and at < since:
            continue
        if last is None or not 0 <= (at - last).total_seconds() <= RUN_GAP_MIN * 60:
            begun = at
        last = at
        out["hours"] = max(out["hours"], (at - begun).total_seconds() / 3600)
        if d.get("kind") == "dig_month" and _num(d.get("tiles")) is not None and _num(d.get("days")):
            out["dug"] += d["tiles"]
            out["dug_days"] += d["days"]
        elif d.get("kind") == "ruler" and d.get("what") == "closed" and d.get("result") == "met" and d.get("did"):
            out["met"] += 1
    return out


def measured(forts: list, name: str) -> dict:
    """{fort: the measure's value over its own last season}"""
    import effects
    from morning_report import value_over
    over = next((m["over"] for q in effects.load() for m in q["measures"] if m["name"] == name), None)
    if over is None:
        raise KeyError(f"no package measures {name!r}")
    out = {}
    for f in forts:
        days = next((x["days"] for x in f["measures"] if x["name"] == name), [])
        v = value_over(days, over)
        if v is not None:
            out[f["label"]] = v
    return out


def _held(vals: dict, test, worst, words: str, among) -> tuple[str, str]:
    """(state, text) of one measure over the forts; `worst` = max or min; `among`: the labels it is wanted of (one not read: never "holds")."""
    if not vals:
        return ELSEWHERE, f"{words}: not read"
    good = sum(1 for v in vals.values() if test(v))
    bad = worst(vals, key=vals.get)
    unread = [x for x in among if x not in vals]
    return (MISSED if good < len(vals) else LITTLE if unread else HOLDS), (
        f"{words}: {good} of {len(vals)} forts, worst {vals[bad]:g} ({bad})" + (f"; not read in {', '.join(unread)}" if unread else ""))


def _names(forts: list) -> list:
    return [f["label"] for f in forts]


def _both(*parts) -> tuple[str, str]:
    states = [s for s, _ in parts]
    state = next((x for x in (MISSED, LITTLE, ELSEWHERE) if x in states), HOLDS)
    return state, "; ".join(t for _, t in parts)


def _founded(fort: dict) -> bool:
    return any("found_fort" in r["types"] for r in fort["rules"].values())


def _grown(fort: dict, days: list) -> list:
    """The days of a measure past the fort's first two winters: founded in these logs, its first two years are left out (the
    ledger has them in their order; a report a season does not say how long it stands for: none of them)."""
    if not _founded(fort):
        return days
    out, skip = [], 2 * YEAR
    for v, d, late in days if fort["ledger"] else []:
        gone = min(d, skip)
        skip -= gone
        if d > gone:
            out.append([v, d - gone, late])
    return out


def deaths(forts, _):
    from morning_report import deaths_a_year
    years, a_year = round(sum(f["years"] for f in forts), 1), deaths_a_year(forts)
    if a_year is None:
        return LITTLE, "under a tenth of a fort-year"
    text = f"{a_year:g} a fort-year over {years:g} ({sum(len(f['deaths']) for f in forts)} dead)"
    if a_year < DEATH_MAX:
        return (HOLDS, text) if years >= DEATH_YEARS else (LITTLE, f"{text}; {DEATH_YEARS} wanted")
    return MISSED, text


def water(forts, _):
    grown = [f for f in forts if not _founded(f) or f["years"] > 2]
    shares, looks = {}, 0
    for f in grown:
        days = next((x["days"] for x in f["measures"] if x["name"] == "wells that give water"), [])
        days = _grown(f, days)
        n = sum(d for _, d, _ in days)
        if n:
            shares[f["label"]] = round(100 * sum(d for v, d, _ in days if v >= 1) / n)
            looks += n
    dry = sum(1 for f in forts for d in f["deaths"] if "thirst" in f"{d.get('cause')} {d.get('why')}".lower())
    if not shares:
        return (MISSED, f"{dry} dead of thirst") if dry else (ELSEWHERE, "no fort past its first year")
    state, text = _held(shares, lambda v: v >= SHARE_WATER, min, f"a well gives water, % of the looks ({SHARE_WATER} wanted)", _names(grown))
    text += f"; {dry} dead of thirst"
    return (MISSED if dry else LITTLE if state == HOLDS and looks < YEAR and any(f["ledger"] for f in grown) else state), text


def mood(forts, _):
    name = "unhappy or worse, % of the citizens"
    state, text = _held(measured(forts, name), lambda v: v < 10, max, "unhappy, the middle of the last days read, %", _names(forts))
    peaks = {f["label"]: max(v for v, _, _ in x["days"]) for f in forts for x in f["measures"] if x["name"] == name and x["days"]}
    if peaks:
        top = max(peaks, key=peaks.get)
        text += f"; highest on any day {peaks[top]:g} ({top})"
        state = LITTLE if state == HOLDS and peaks[top] >= 10 else state
    return state, text


def world(forts, _):
    """Crimes and feelings are all the reports keep: that 90% of the mandates were met is never said by these."""
    state, text = _both(_held(measured(forts, "mandate crimes on record"), lambda v: v == 0, max, "mandate crimes", _names(forts)),
                        _held(measured(forts, "worst trade feeling (0 terrible, 4 good)"), lambda v: v > 0, min, "worst trade feeling", _names(forts)))
    return LITTLE if state == HOLDS else state, text + "; how many mandates were met, and the meetings: not counted here"


def digging(forts, more):
    a_year = {k: round(m["dug"] * YEAR / m["dug_days"]) for k, m in more.items() if m["dug_days"] >= YEAR / 2}
    if not a_year:
        return ELSEWHERE, "the journal's dig_month (since 0.117) for half a year at least"
    return _held(a_year, lambda v: v >= 1000, min, "tiles dug a year", _names(forts))


def ruler(forts, more):
    met = {k: m["met"] for k, m in more.items() if m["met"]}
    played = [f["label"] for f in forts if f["kinds"].get("ruler")]
    if not played:
        return ELSEWHERE, "no ruler played"
    return _held({k: met.get(k, 0) for k in played}, lambda v: v >= 2, min, "works ended by the ruler's own steps", played)


def running(forts, more):
    long = max(more, key=lambda k: more[k]["hours"])
    errors = sum(sum(f["errors"].values()) for f in forts)
    text = f"longest run {int(more[long]['hours'] * 10) / 10:g} hours ({long}), {errors} errors in the program"
    return (MISSED if errors else HOLDS if more[long]["hours"] >= RUN_HOURS else LITTLE), text + "; the way back after a fault: the drills (docs/night-queue.md)"


def _measure(*rows):
    def read(forts, _):
        return _both(*(_held(measured(forts, name), test, worst, words, _names(forts)) for name, test, worst, words in rows))
    return read


def _else(what):
    return lambda forts, _: (ELSEWHERE, what)


LINES = [
    ("Deaths", "under 0.3 a fort-year over 24 fort-years, none from a closed cause; forts reach year 12", deaths),
    ("Water", "a well that gives water, or stored water, on 95% of days from the second winter; nobody dead of thirst", water),
    ("Food and drink", "no drink over 60%, half the meals good",
     _measure(("percent of the drink of one kind", lambda v: v <= 60, max, "the commonest drink, %"),
              ("percent of the meals that are good", lambda v: v >= 50, min, "good meals, %"))),
    ("Mood", "under 10% unhappy in every fort, no jump after a fight", mood),
    ("Work", "the worker floor holds; under 3% stuck",
     _measure(("adults at work over the floor of this fort's type", lambda v: v >= 0, min, "workers over the type's floor"),
              ("orders cancelled as stuck, % of the last 200", lambda v: v < 3, max, "orders stuck, %"))),
    ("Digging", "over 1,000 tiles a year while there is something to dig", digging),
    ("Army", "every squad trains; soldiers within 5 of the wanted number",
     _measure(("squads with no room to train in that they can walk to", lambda v: v == 0, max, "squads without a room"),
              ("soldiers past the workers' floor", lambda v: v <= 5, max, "soldiers too many"),
              ("mean skill of the weakest melee squad", lambda v: v >= 2, min, "skill of the weakest squad (2 and more)"))),
    ("Defence", "eight staged armies beaten, nobody lost in a refuge, a hole in the wall answered",
     _else("the bench's results: `ground --armies 8`, `refuge`, `breach`")),
    ("World", "90% of makeable mandates met, every meeting ended, own people never \"terrible\"", world),
    ("Big works", "each done once on a map that allows it, its gate seen shut", _else("the bench's results: the `works_*` scenes")),
    ("Variety", "six forts that differ on five measures; every slider kept shows", _else("tools/fort_types.py, tools/slider_replay.py")),
    ("Ruler", "a live ruler finishes works under the cap, visible in the game", ruler),
    ("Running", "72 hours unattended; back within 10 minutes after a fault", running),
    ("Code", "every switched-on rule has acted, or a test shows it does", _else("tools/idle_rules.py, docs/idle-rules-0118.md")),
]


def state(forts: list, more: dict) -> list[dict]:
    out = []
    for area, wanted, read in LINES:
        s, text = read(forts, more)
        out.append({"area": area, "wanted": wanted, "state": s, "now": text})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--since")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    import morning
    since = datetime.fromisoformat(a.since) if a.since else None
    forts, said = morning.read_all(a.folders, since)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not forts:
        print("No fort found. " + "; ".join(said))
        return 1
    rows = state(forts, {f["label"]: journal(f, since) for f in forts})
    print(f"{len(forts)} forts, {sum(f['years'] for f in forts):.1f} fort-years\n\n| Area | State | These logs say | Wanted |\n| --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['area']} | {r['state']} | {r['now']} | {r['wanted']} |")
    for t in said:
        print("Not read: " + t)
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
