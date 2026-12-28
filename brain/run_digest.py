"""The finished run, read for the offline rule-writer (Phase 14 §5 step 1's
input; 30 Nov 2026). No tokens: it only reads the fort's logs.

    python brain/run_digest.py <fort logs dir> [--keeper-log logs/unattended.log]
                               [--since 2026-11-29T21:00] [--hours 24] [--json]

From one fort's log folder (logs/forts/<site>: the journals) and its keeper
log, over a window:
  deaths     citizen deaths by class (experiment.death_class at its current
             version, the journals around the death read too; each dwarf once),
             their episodes and the worst killers, named; "unknown" when the
             journals can't be read whole
  refused    the rules most often refused, with their reason (numbers taken out)
  loops      rules that did the same action 10+ times in a real hour
  quiet      the quiet-rule check's lines (planner_quiet; from the keeper log,
             one per target, the newest)
  outcomes   the outcome log's verdicts per kind (helped / none / hurt / unclear)
  knobs      the numbers an experiment may change (ADJUST_BOUNDS)
The markdown is what the rule-writer's prompt carries (rule_writer.py); the
JSON is the same, for a script.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import death_ledger as DL  # noqa: E402
import experiment as X  # noqa: E402

LOOP_MIN = 10
TOP = 12
_NUM = re.compile(r"\b\d+(\.\d+)?\b")
_QUIET = re.compile(r"note: (quiet rule: .*)$")
_TS = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]")


def _short(text, n=140) -> str:
    return _NUM.sub("#", str(text or "")).strip()[:n]


def _in(t, since, until) -> bool:
    return t is not None and (since is None or t >= since) and (until is None or t <= until)


def rows(folder, since: datetime | None = None, until: datetime | None = None):
    """(time, row) for every journal row of one fort folder (rotated files
    oldest first) inside the window; rows without a readable time skipped.
    Shared with suggest_inbox.py."""
    for f in X._journal_files(Path(folder)):
        for d in X._jsonl(f):
            if not isinstance(d, dict):
                continue
            t = X._time(d.get("time"))
            if _in(t, since, until):
                yield t, d


def quiet_lines(keeper_log, since: datetime | None = None, until: datetime | None = None) -> list:
    """(time, "quiet rule: ...") for each planner_quiet line of the keeper log
    inside the window, in file order. Shared with suggest_inbox.py.
    (0.118v) The turned-over logs too (unattended.old3.log ... .old.log), the oldest first: what was said
    just before a turn-over was lost to the next look."""
    out = []
    if not keeper_log:
        return out
    p = Path(keeper_log)
    old = sorted(((int(m[1] or 1), f) for f in p.parent.glob(p.stem + ".old*" + p.suffix)
                  if (m := re.fullmatch(re.escape(p.stem) + r"\.old(\d*)" + re.escape(p.suffix), f.name))), reverse=True)
    for f in [f for _, f in old] + [p]:
        try:
            if since and f is not p and f.stat().st_mtime < since.timestamp():
                continue                          # (its last line is older than the window)
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = _QUIET.search(line.rstrip("\n"))
                    ts = _TS.match(line)
                    if not m or not ts:
                        continue
                    try:
                        t = datetime.fromisoformat(ts.group(1).replace(" ", "T"))
                    except ValueError:
                        continue
                    if _in(t, since, until):
                        out.append((t, m.group(1)))
        except OSError:                           # (none yet, or turned over while we looked)
            continue
    return out


def digest(folder, keeper_log=None, since: datetime | None = None, until: datetime | None = None,
           version: int = X.DEATH_CLASS_VERSION) -> dict:
    folder = Path(folder)
    # (item4) every row, the window's edges too: a beast that came the hour
    # before `since` still killed the citizen who died after it
    all_rows, problems = X.fort_journal(folder)
    beasts = X.beast_sightings(all_rows) if version >= 2 else None
    dead = DL.deaths(all_rows, since, until)
    deaths = Counter()
    killers = Counter()
    for x in dead:
        ev, t = x["event"], x["time"]
        c = x["class"] if version >= 3 else X.death_class(ev, beasts, t, version)
        deaths[c] += 1
        who = ev.get("killer") or ev.get("cause") or "?"
        if (c == "great_beast" or x["killer_class"] == "great_beast") and not ev.get("killer"):
            b = _beast_named(ev, t, beasts)
            if b:
                who = f"{ev.get('cause') or '?'} by {b}"
        killers[(c, str(who)[:60])] += 1
    refused = Counter()
    per_hour = defaultdict(Counter)
    outcomes = defaultdict(Counter)
    first = last = None
    for d in all_rows:
        t = X._time(d.get("time"))
        if not _in(t, since, until):
            continue
        first = t if first is None or t < first else first
        last = t if last is None or t > last else last
        k = d.get("kind")
        if k == "decision":
            r = d.get("result")
            rule = str(d.get("rule") or "?")
            if isinstance(r, dict) and r.get("ok") is False:
                refused[(rule, _short(r.get("error") or r.get("refused") or "refused"))] += 1
            act = json.dumps(d.get("action"), sort_keys=True)[:200]
            per_hour[(rule, act)][t.strftime("%Y-%m-%d %H")] += 1
        elif k == "outcome":
            outcomes[str(d.get("of") or "?")][str(d.get("verdict") or "?")] += 1
    loops = []
    for (rule, act), hours in per_hour.items():
        top = max(hours.values())
        if top >= LOOP_MIN:
            loops.append({"rule": rule, "action": act, "max_per_hour": top, "hours": len(hours)})
    loops.sort(key=lambda x: -x["max_per_hour"])
    quiet = {}
    for t, line in quiet_lines(keeper_log, since, until):
        quiet[_short(line.split(",")[0])] = line[:300]      # (the target, not its numbers of the day)
    if not problems and first is None:
        problems = ["the journal has nothing in the window"]
    return {
        "death_class_version": version,
        "window": {"from": first.isoformat() if first else None, "to": last.isoformat() if last else None},
        "problems": problems,            # not empty: the deaths below are at least these, not all
        "deaths": {c: deaths.get(c, 0) if deaths.get(c) or not problems else None
                   for c in X.CLASSES_BY_VERSION[version]},
        "episodes": DL.episodes(dead) if not problems else None,
        "killers": [{"class": c, "killer": k, "n": n} for (c, k), n in killers.most_common(TOP)],
        "refused": [{"rule": r, "why": w, "n": n} for (r, w), n in refused.most_common(TOP)],
        "loops": loops[:8],
        "quiet": sorted(quiet.values()),
        "outcomes": {k: dict(v) for k, v in sorted(outcomes.items())},
        "knobs": {k: list(v) if isinstance(v, (tuple, list)) else v for k, v in X._bounds().items()},
    }


def _beast_named(ev, t, beasts):
    """The name of the great beast a killer-less beast death is put to."""
    for b in beasts or ():
        if X._beast_near(ev, t, [b]):
            return b.get("name") or "a great beast"
    return None


def markdown(dg: dict, fort: str = "") -> str:
    w = dg["window"]
    out = [f"# The run{(' of ' + fort) if fort else ''}: {w['from']} to {w['to']}", "",
           f"## Citizen deaths by class (death_class v{dg.get('death_class_version', 1)})", ""]
    if dg.get("problems"):
        out += ["The journals are not whole (" + "; ".join(dg["problems"]) + "): the numbers are the least there were.", ""]
    out += [f"- {c.replace('_', ' ')}: {n if n is not None else 'unknown'}" for c, n in dg["deaths"].items()]
    if dg.get("episodes") is not None:
        out += [f"- in {dg['episodes']} episode(s) (deaths under a game month apart are one)"]
    if dg["killers"]:
        out += ["", "Worst killers:"] + [f"- {k['killer']} ({k['class'].replace('_', ' ')}): {k['n']}"
                                         for k in dg["killers"]]
    out += ["", "## Quiet rules (a target unmet while its rule stays quiet)", ""]
    out += [f"- {q}" for q in dg["quiet"]] or ["- none"]
    out += ["", "## Rules most often refused", ""]
    out += [f"- {r['rule']} x{r['n']}: {r['why']}" for r in dg["refused"]] or ["- none"]
    out += ["", f"## Possible loops (the same action {LOOP_MIN}+ times in a real hour)", ""]
    out += [f"- {l['rule']} x{l['max_per_hour']}/h over {l['hours']} hour(s): {l['action'][:120]}"
            for l in dg["loops"]] or ["- none"]
    out += ["", "## Outcome verdicts by kind", ""]
    out += [f"- {k}: " + ", ".join(f"{v} {n}" for v, n in sorted(c.items())) for k, c in dg["outcomes"].items()] \
        or ["- none"]
    out += ["", "## Numbers an experiment may change (ADJUST_BOUNDS: low, high)", ""]
    out += [f"- {k}: {v}" for k, v in dg["knobs"].items()]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--keeper-log")
    ap.add_argument("--since")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    since = datetime.fromisoformat(a.since) if a.since else None
    until = since + timedelta(hours=a.hours) if (since and a.hours) else None
    dg = digest(a.folder, a.keeper_log, since, until)
    print(json.dumps(dg, indent=1, ensure_ascii=False) if a.json else markdown(dg, Path(a.folder).name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
