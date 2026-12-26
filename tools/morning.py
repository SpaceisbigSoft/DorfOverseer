"""The morning report (0.110): one page over any run folders, the worst first.

    python tools/morning.py <run folder> ...          a fort's logs, a bench run, a DF-AI folder, or a folder of these
        [--since 2026-12-24T22:00 | --hours 10]       only what was written since (a DF-AI folder's journals hold weeks)
        [--before <folder or an earlier .json> ...]   what changed since that run
        [--night <a night's folder>]                  its jobs too (night_queue.py): which fort was which, what never started
        [--inbox <folder with suggestions.json>]      its open entries that speak of what was found
        [--out <folder>] [--name morning]             writes morning.md, morning.html, morning.json (default: logs/)

Reads only. What it can't read it leaves out and says so. brain/morning_report.py says how the harm is reckoned.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))


def read_all(folders, since=None) -> tuple[list, list]:
    """(the forts, the lines about what could not be read)."""
    import morning_read
    forts, said, names = [], [], {}
    for folder in folders:
        places = morning_read.find_forts(folder, since)
        if not places:
            said.append(f"{folder}: no fort's journal there" + (" since then" if since else ""))
        for p in places:
            try:
                f = morning_read.read_fort(p, since)
            except Exception as e:  # noqa: BLE001  (one bad folder never costs the page)
                said.append(f"{p['folder']}: not read ({type(e).__name__}: {str(e)[:120]})")
                continue
            names[f["label"]] = names.get(f["label"], 0) + 1
            if names[f["label"]] > 1:
                f["label"] += f"-{names[f['label']]}"
            forts.append(f)
    return forts, said


def run(folders, since=None, before=None, inbox=None, title=None, night=None) -> dict:
    """{"md", "html", "json", "found", "packages", "said"}: for the night queue as for the command line."""
    import effects
    import morning_report as R
    regs = effects.load()
    jobs, unread = None, []
    if night:
        import morning_night
        try:
            jobs = morning_night.read(night)
            folders = folders or [x for j in jobs for x in j["logs"]]        # (0.117: the night alone names them)
        except (OSError, ValueError, KeyError, TypeError) as e:
            unread.append(f"{night}: its jobs were not read ({type(e).__name__}: {str(e)[:120]})")
    forts, said = read_all(folders, since)
    said += unread
    if jobs is not None:
        morning_night.label(forts, jobs)
    found = R.findings(forts, regs)
    packs = R.packages(forts, regs)
    now, diff = R.numbers(forts, found), None
    if before:
        first = Path(before[0])
        try:
            old = json.loads(first.read_text(encoding="utf-8"))["numbers"] if first.is_file() else None
        except (OSError, ValueError, KeyError) as e:
            old = None
            said.append(f"{first}: not read ({type(e).__name__})")
        if old is None and first.is_dir():
            ofs, more = read_all(before)
            said += more
            old = R.numbers(ofs, R.findings(ofs, regs)) if ofs else None
        diff = R.difference(now, old) if old else None
    box = None
    if inbox:
        p = Path(inbox) / "suggestions.json" if Path(inbox).is_dir() else Path(inbox)
        try:
            e = json.loads(p.read_text(encoding="utf-8"))["entries"]
            box = R.inbox(list(e.values()) if isinstance(e, dict) else e, found)
        except (OSError, ValueError, KeyError, TypeError) as err:
            said.append(f"{p}: not read ({type(err).__name__})")
    broken = dict(effects.BROKEN)
    for f in forts:
        broken.update(f["broken_effects"])
    bs = R.blocks(forts, found, packs, diff, box, broken, title or f"Morning report, {datetime.now():%d %b %Y %H:%M}")
    if jobs is not None:
        try:
            bs[2:2] = morning_night.blocks(forts, jobs)          # (under the heading and the first line)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            said.append(f"the night's jobs: {type(e).__name__}: {str(e)[:120]}")
    if said:
        bs.append(("p", "Not read: " + "; ".join(said) + "."))
    return {"md": R.markdown(bs), "html": R.html(bs), "found": found, "packages": packs, "said": said, "forts": forts, "jobs": jobs,
            "json": {"time": datetime.now().isoformat(timespec="seconds"), "folders": [str(f) for f in folders], "numbers": now, "found": found[:60],
                     "packages": packs}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--night")
    ap.add_argument("--since")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--before", nargs="+")
    ap.add_argument("--inbox")
    ap.add_argument("--out", default=os.environ.get("DFAI_LOG_DIR") or str(ROOT / "logs"))
    ap.add_argument("--name", default="morning")
    a = ap.parse_args(argv)
    since = datetime.fromisoformat(a.since) if a.since else datetime.now() - timedelta(hours=a.hours) if a.hours else None
    got = run(a.folders, since, a.before, a.inbox, night=a.night)
    if not got["forts"] and not got["jobs"]:
        print("No fort found. " + "; ".join(got["said"]))
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("md", "html", "json"):
        text = got[ext] if ext != "json" else json.dumps(got["json"], ensure_ascii=False, indent=1)
        (out / f"{a.name}.{ext}").write_text(text, encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")        # a console that has no such letters
    print(got["md"].split("\n## Deaths")[0].split("\n## Packages")[0].rstrip())
    print(f"\nThe whole page: {out / (a.name + '.html')} (and .md, .json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
