"""Is a run's evidence whole? (23 Dec 2026, for experiment.py and
run_digest.py.) A missing journal, a line that can't be read, a run that
ended early or a reload to an older save must never read as "nobody died":
each is said in words, and the measure that rests on it is unknown.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

GAP_MIN_S = 30 * 60           # the longest silence that still counts as one run (or 10% of the window)
SLACK_MIN_S = 10 * 60         # how late a series may start (or 5%); and end (or 2%)
RELOAD_TICKS = 2400           # the game date gone back this far: an older save was loaded
REPLAY_SHARE = 0.1            # more of the window than this played again: not comparable
_KIND = re.compile(r'"kind"\s*:\s*"([a-z_]+)"')


def _time(s):
    try:
        return datetime.fromisoformat(str(s)[:19])
    except (TypeError, ValueError):
        return None


def read_lines(path: Path) -> tuple[list, list]:
    """(rows, problems) of one .jsonl file. A broken line is a problem unless
    what is left of it shows a row that is no event (so no death is lost)."""
    rows, problems = [], []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return [], [f"{path.name} can't be read ({type(e).__name__})"]
    bad = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except ValueError:
            d = None
        if isinstance(d, dict):
            rows.append(d)
            continue
        m = _KIND.search(line)
        bad += not (m and m.group(1) != "event")
    if bad:
        problems.append(f"{path.name}: {bad} line(s) can't be read, a death may be among them")
    return rows, problems


def journal(folder, files) -> tuple[list, list]:
    """(rows, problems) of a fort's journals, `files` oldest first."""
    if not files:
        return [], [f"no journal in {Path(folder).name or folder}"]
    rows, problems = [], []
    for f in files:
        r, p = read_lines(f)
        rows += r
        problems += p
    nums = [int(f.name.split(".")[1]) for f in files if f.name.count(".") == 2 and f.name.split(".")[1].isdigit()]
    if nums and sorted(nums) != list(range(1, max(nums) + 1)) or (nums and files[-1].name != "journal.jsonl"):
        problems.append("a journal file is missing between the others")
    if not rows and not problems:
        problems.append("the journal is empty")
    return rows, problems


def window_problems(times, start: datetime, end: datetime, what: str) -> list:
    """What is missing of [start, end] in a series of row times."""
    secs = (end - start).total_seconds()
    ts = sorted(t for t in times if t is not None and start <= t <= end)
    if not ts:
        return [f"the {what} has nothing in the window"]
    out = []
    if (ts[0] - start).total_seconds() > max(SLACK_MIN_S, 0.05 * secs):
        out.append(f"the {what} starts at {ts[0]:%d %b %H:%M}, the run at {start:%H:%M}")
    if (end - ts[-1]).total_seconds() > max(SLACK_MIN_S / 2, 0.02 * secs):
        out.append(f"the {what} ends at {ts[-1]:%d %b %H:%M}, the mark is {end:%d %b %H:%M}: a partial run")
    gap, at = max(((b - a, a) for a, b in zip(ts, ts[1:])), default=(timedelta(0), None))
    if gap.total_seconds() > max(GAP_MIN_S, 0.1 * secs):
        out.append(f"the {what} is silent for {gap.total_seconds() / 60:.0f} min from {at:%d %b %H:%M}")
    return out


def clock(perf, rows, tick_of) -> list:
    """(time, tick) samples in time order, from perf.jsonl rows and the
    journal's dated rows (perf keeps one old file only: a long run loses its
    beginning there, the journal does not)."""
    out = [(_time(d.get("time")), d.get("tick")) for d in perf]
    out += [(_time(d.get("time")), tick_of(d.get("date"))) for d in rows if isinstance(d.get("date"), dict)]
    return sorted((t, k) for t, k in out if t is not None and isinstance(k, int) and not isinstance(k, bool))


def progress(samples) -> dict:
    """New game ticks won, over a clock's samples: a stretch played again
    after a reload is not counted twice. {ticks, reloads, replayed}."""
    if not samples:
        return {"ticks": 0, "reloads": 0, "replayed": 0}
    first = top = prev = samples[0][1]
    reloads = replayed = 0
    for _, k in samples[1:]:
        if prev - k >= RELOAD_TICKS:
            reloads += 1
            replayed += prev - k
        prev = k
        top = max(top, k)
    return {"ticks": top - first, "reloads": reloads, "replayed": replayed}


def reload_problem(p: dict) -> list:
    done = p["ticks"] + p["replayed"]
    if p["replayed"] and p["replayed"] > REPLAY_SHARE * done:
        return [f"{p['reloads']} reload(s) of an older save: {p['replayed'] // 1200} game days played again"]
    return []
