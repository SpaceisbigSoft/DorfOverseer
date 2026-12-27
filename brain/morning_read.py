"""(0.110) What a run left on the disk, read for the morning report (morning_report.py): journals, the
keeper's log, the effect ledger, the saved reports. Works on old logs too: what isn't there is empty.

find_forts(folder)   the forts below a folder: a fort's own log folder (journal.jsonl in it), a run's folder
                     (forts/<fort>/ beside unattended.log), a DF-AI folder (logs/...), or one that holds several
read_fort(place)     everything of one fort, counted, as a plain dict (JSON-safe: a report can be kept for comparing)
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DAY_TICKS, YEAR_DAYS = 1200, 336
STAMP = re.compile(r"^\[(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d)\]\s?")
TRIED = re.compile(r"On trial in this fort \(config\.json switches_on\): ([\w, ]+)\.")
CONNECTED = re.compile(r"Connected: bridge ([0-9][0-9A-Za-z.\-]*)")
ERROR = re.compile(r"^\s*((?:\w+\.)*[A-Z]\w*(?:Error|Exception|Exit|Interrupt)\b.*)")
STEP_FAILED = re.compile(r"\b(?:Step (\w+) failed|rule (\w+) failed)\b[: ]*(.{0,120})")
STUCK_ORDER = re.compile(r"\bthe AI's (\w+) orders?\b|\bof the AI's (\w+) orders\b")
# an answer that counts something done under one of these words did something each time
DID = {"given", "joined", "widened", "assigned", "changed", "released", "placed", "made", "moved", "marked", "freed", "added",
       "removed", "watered", "fed", "housed", "loosened", "cleared", "cancelled", "killed", "helped", "ended", "sent", "bought",
       "written", "fetched", "linked", "traps", "designated", "first", "set", "picked", "weapons", "shields_added", "painted",
       "sent_home", "sheltered", "opened", "relisted", "bolts", "unlinked", "queued", "designations", "trees", "jobs", "lines"}
WHERE = {"at", "x", "y", "z", "action", "invalidates", "ms", "tick", "time", "names", "name", "report", "note", "job_id", "job_ids"}
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def when(text) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text)[:19].replace(" ", "T"))
    except ValueError:
        return None


def words_of(text, n: int = 150, quotes: bool = False) -> str:
    """A reason without its numbers, paths and (`quotes`: kept) quoted names: the same trouble reads the same."""
    s = re.sub(r"\S*\\\S*", "...", " ".join(str(text or "?").split()))
    return _NUMBER.sub("#", s if quotes else re.sub(r'"[^"]{1,60}"', '"..."', s))[:n]


def rotated(folder: Path, stem: str) -> list[Path]:
    """journal.4.jsonl ... journal.jsonl, the oldest first."""
    old = [(int(p.name.split(".")[-2]), p) for p in folder.glob(f"{stem}.*.jsonl") if p.name.split(".")[-2].isdigit()]
    return [p for _, p in sorted(old, reverse=True)] + ([folder / f"{stem}.jsonl"] if (folder / f"{stem}.jsonl").is_file() else [])


def jsonl(paths, since=None):
    for p in paths:
        try:
            with p.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(d, dict) and (since is None or (when(d.get("time")) or datetime.max) >= since):
                        yield d
        except OSError:
            continue


def _logs(folder: Path) -> list[Path]:
    # (0.118) every turned-over log, the oldest first: the last two hold some eleven hours
    old = sorted(((int(m[1] or 1), p) for p in folder.glob("unattended.old*.log") if (m := re.fullmatch(r"unattended\.old(\d*)\.log", p.name))),
                 reverse=True)
    got = [p for _, p in old] + [p for p in (folder / "unattended.log",) if p.is_file()]
    if not got and (folder / "keeper-console.txt").is_file():
        got = [folder / "keeper-console.txt"]
    return got + [folder / n for n in ("overseer-errors.old.log", "overseer-errors.log") if (folder / n).is_file()]


def find_forts(folder, since=None, depth: int = 4) -> list[dict]:
    """[{"label", "folder", "logs", "config"}] below a folder."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    if (folder / "journal.jsonl").is_file():
        return [{"label": folder.name, "folder": folder, "logs": _logs(folder), "config": folder / "config.json"}]
    for base in (folder / "logs", folder):
        inner = sorted((p for p in (base / "forts").glob("*") if (p / "journal.jsonl").is_file()),
                       key=lambda p: -(p / "journal.jsonl").stat().st_mtime) if (base / "forts").is_dir() else []
        if inner:
            keep = [p for p in inner if since is None or (p / "journal.jsonl").stat().st_mtime >= since.timestamp()]
            keep = keep if since is not None else inner[:1]             # no date given: the one played last
            home = folder.parent if folder.name.lower() == "logs" else folder           # (0.117: DF-AI-B\\logs is DF-AI-B's)
            slot = folder.parents[2] if folder.parent.name == "scenario-runs" and len(folder.parents) > 2 else home
            return [{"label": home.name + (f"/{p.name}" if len(keep) > 1 else ""), "folder": p, "logs": _logs(base),
                     "config": slot / "config.json", "run": folder} for p in keep]
    out = []
    if depth > 0:
        for p in sorted(folder.iterdir()):
            if p.is_dir() and not p.name.startswith("."):
                out += find_forts(p, since, depth - 1)
    return out


def _answer(r: dict) -> tuple[str, bool]:
    """(the answer without places and times, does it count something done)."""
    did = any(k in DID and ((isinstance(v, (int, float)) and v > 0) or (isinstance(v, (list, dict)) and v) or v is True) for k, v in r.items())
    did = did or any(k.endswith("_id") and k not in ("entrance_id", "squad_id", "project_id", "unit_id", "zone_id", "building_id", "site_id")
                     for k in r)                                      # a new order, a new building: it made something
    return json.dumps({k: v for k, v in r.items() if k not in WHERE}, sort_keys=True, default=str)[:300], did


def _decisions(rows, out: dict) -> None:
    from planner_attempts import attempt_text
    rules = defaultdict(lambda: {"ok": 0, "refused": 0, "lost": 0, "why": Counter(), "types": Counter()})
    same: dict = defaultdict(lambda: {"n": 0, "answers": Counter(), "did": 0, "stages": [], "nothing": 0, "days": []})
    toggles: dict = defaultdict(list)
    recipes: dict = defaultdict(lambda: [0, 0])
    for d in rows:
        a, r = d.get("action"), d.get("result")
        if d.get("mode") == "dry-run" or not isinstance(a, dict) or not isinstance(r, dict) or not a.get("type"):
            continue
        t, rule, ok, day = str(a["type"]), str(d.get("rule") or "?"), r.get("ok"), _day(d.get("date"))
        q = rules[rule]
        q["types"][t] += 1
        if t == "work_order" and ok is True:
            recipes[str(a.get("recipe"))][0] += 1
        if t == "cancel_work_order" and ok is True and re.search(r"stuck|hasn't moved", str(d.get("reason"))):
            m = STUCK_ORDER.search(str(d.get("reason")))
            if m:
                recipes[m.group(1) or m.group(2)][1] += 1
        if ok is not True:
            q["refused" if ok is False else "lost"] += 1
            q["why"][words_of(r.get("error"))] += 1
            continue
        q["ok"] += 1
        target = attempt_text(a)[:240]
        s = same[(rule, t, target)]
        s["n"] += 1
        s["days"].append(day)
        text, did = _answer(r)
        s["did"] += did
        s["nothing"] += bool(r.get("nothing_to_do") or r.get("already") is True or r.get("waiting"))
        s["answers"][text] += 1
        if isinstance(r.get("stage"), str):
            s["stages"].append((day, r["stage"]))
        for k in ("on", "close"):
            if isinstance(a.get(k), bool):
                toggles[(rule, t, attempt_text({x: v for x, v in a.items() if x != k})[:200])].append((day, a[k]))
    out["rules"] = {k: {**v, "why": dict(v["why"].most_common(8)), "types": dict(v["types"])} for k, v in sorted(rules.items())}
    out["same"] = [{"rule": k[0], "type": k[1], "target": k[2], "n": s["n"], "top": s["answers"].most_common(1)[0][1], "did": s["did"],
                    "nothing": s["nothing"], "back": _returns(s["stages"]), "answer": s["answers"].most_common(1)[0][0],
                    "stages": [x for x, _ in Counter(v for _, v in s["stages"]).most_common(4)],
                    "days": [min(x for x in s["days"] if x is not None), max(x for x in s["days"] if x is not None)]
                    if any(x is not None for x in s["days"]) else None}
                   for k, s in same.items() if s["n"] >= 10]
    out["toggles"] = [{"rule": k[0], "type": k[1], "target": k[2], "back": n} for k, v in toggles.items() if (n := _returns(v)) >= 5]
    out["orders"] = {k: {"ordered": v[0], "stuck": v[1]} for k, v in sorted(recipes.items())}


def _returns(seq, within: int = 28) -> int:
    """How often it came back to a stage it had left (A, B, A) inside so many days."""
    runs: list = []
    for day, v in seq:
        if not runs or runs[-1][1] != v:
            runs.append((day, v))
    return sum(1 for a, b in zip(runs, runs[2:]) if a[1] == b[1] and (a[0] is None or b[0] is None or b[0] - a[0] <= within))


def _day(date) -> int | None:
    if not isinstance(date, dict) or not isinstance(date.get("year"), int) or not isinstance(date.get("tick"), (int, float)):
        return None
    return date["year"] * YEAR_DAYS + int(date["tick"]) // DAY_TICKS


def _built(rows) -> dict:
    """What still stands ordered and unbuilt at the end, by what holds it up."""
    last: dict = {}
    for d in rows:
        if d.get("key"):
            last[str(d["key"])] = d
    out: dict = {}
    for d in last.values():
        if d.get("state") != "overdue":
            continue
        k = str(d.get("thing") or {"reach": "nobody can get there", "parts": "a part is missing"}.get(d.get("by"), d.get("by") or "?"))
        e = out.setdefault(k, {"n": 0, "days": 0, "what": {}})
        e["n"] += int(d.get("n") or 1)
        e["days"] = max(e["days"], int(d.get("days") or 0))
        e["what"][str(d.get("what"))] = e["what"].get(str(d.get("what")), 0) + int(d.get("n") or 1)
    return out


def _keeper(paths, since, out: dict) -> None:
    errors, steps, span, versions, tried = Counter(), Counter(), [None, None], [], []
    for p in paths:
        waits = 0
        try:
            fh = p.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                m = STAMP.match(line)
                t = when(m.group(1)) if m else None
                if t:
                    if since and t < since:
                        waits = 0
                        continue
                    span = [min(span[0] or t, t), max(span[1] or t, t)]
                text = line[m.end():].rstrip() if m else line.rstrip()
                if "Traceback (most recent call last)" in text:
                    if waits:
                        errors["(an error whose last line is cut off)"] += 1
                    waits = 60
                    continue
                if waits:
                    e = ERROR.match(text)
                    waits = 0 if e else waits - 1
                    if e or not waits:
                        errors[words_of(e.group(1)) if e else "(an error whose last line is cut off)"] += 1
                    if e:
                        continue
                if " failed" in text:
                    f = STEP_FAILED.search(text)
                    if f:
                        steps[words_of(f"{f.group(1) or f.group(2)}: {f.group(3)}", 110)] += 1
                if "On trial in this fort" in text and (v := TRIED.search(text)):
                    tried = v.group(1).split(", ")               # (the overseer's own word: what it did switch on)
                if "Connected: bridge" in text:
                    v = CONNECTED.search(text)
                    if v and v.group(1) not in versions:
                        versions.append(v.group(1))
            if waits:
                errors["(an error whose last line is cut off)"] += 1
    out["errors"], out["failed_steps"] = dict(errors.most_common(20)), dict(steps.most_common(20))
    out["versions"], out["tried"] = versions[-3:], tried
    out["log_hours"] = round((span[1] - span[0]).total_seconds() / 3600, 1) if span[0] else None


def _effects(folder: Path, since, out: dict) -> None:
    """The effect ledger's rows: verdicts by package and action, each measure's days, which packages were on."""
    verdicts: dict = {}
    series: dict = {}
    packs: dict = {}
    never: list = []
    day0 = day1 = None
    seen_any = False
    for d in jsonl(rotated(folder, "effects"), since):
        seen_any, day = True, d.get("day")
        if isinstance(day, int):
            day0, day1 = day if day0 is None else min(day0, day), day if day1 is None else max(day1, day)
        if d.get("kind") == "start":
            for f, q in (d.get("packages") or {}).items():
                old = packs.get(f)
                packs[f] = {**q, "changed": bool(old and (old.get("changed") or old.get("on") != q.get("on")))}
            out["broken_effects"] = d.get("broken") or {}
        elif d.get("kind") == "effect":
            e = verdicts.setdefault(str(d.get("file")), {}).setdefault(str(d.get("action")), {"what": d.get("what"), "class": d.get("class"), "asked": 0})
            e[str(d.get("verdict"))] = e.get(str(d.get("verdict")), 0) + 1
            e["asked"] += int(d.get("asked") or 1)
            if d.get("verdict") in ("never", "undone"):
                never.append({k: d.get(k) for k in ("file", "package", "action", "what", "class", "rule", "target", "asked", "verdict", "day")})
        elif d.get("kind") == "day" and isinstance(day, int):
            for f, ms in (d.get("m") or {}).items():
                for name, v in ms.items():
                    series.setdefault((str(f), name), []).append((day, v))
    out["ledger"] = seen_any
    out["packages"] = packs
    out["effects"] = verdicts
    out["never"] = never[-400:]
    out["measures"] = [{"file": f, "name": n, "days": _spread(v, day1)} for (f, n), v in series.items()]


def _spread(changes: list, end: int | None) -> list:
    """[[value, days it stood]] from the days it changed, the last season only is kept apart: [value, days, days in it]."""
    out: list = []
    changes = sorted(changes, key=lambda x: x[0])
    for i, (day, v) in enumerate(changes):
        to = changes[i + 1][0] if i + 1 < len(changes) else (end if end is not None else day) + 1
        if v is not None and to > day:
            out.append([v, to - day, max(0, to - max(day, (end or day) - 83))])
    return out


def _states(folder: Path, since, out: dict) -> None:
    """Without a ledger: the measures read from the reports kept each season (states/)."""
    import effects
    if out["ledger"]:
        return
    got: dict = {}
    files = sorted((folder / "states").glob("*.json"), key=lambda p: p.stat().st_mtime) if (folder / "states").is_dir() else []
    for p in files:
        if since and p.stat().st_mtime < since.timestamp():
            continue
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for q in effects.load():
            for m in q["measures"]:
                try:
                    v = m["read"](s)
                except Exception:  # noqa: BLE001
                    v = None
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    got.setdefault((q["file"], m["name"]), []).append([v, 1, 1])
    out["measures"] = [{"file": f, "name": n, "days": v} for (f, n), v in got.items()]


def _config_off(path: Path, run: Path) -> list:
    """(0.117: a run of the bench or the night has its settings beside its log, in bench-config.json: they win over the slot's)"""
    try:
        own = json.loads((run / "bench-config.json").read_text(encoding="utf-8"))["config"]
        if isinstance(own.get("switches_off"), list):
            return [x for x in own["switches_off"] if isinstance(x, str)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        v = json.loads(Path(path).read_text(encoding="utf-8")).get("switches_off")
        return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
    except (OSError, ValueError, AttributeError):
        return []


def _presets(run: Path, rows) -> list:
    """The fort types the game took in this run; one the save had already is only in the run's keeper-preset.json."""
    got = [d.get("preset") for d in rows if d.get("kind") == "preset"]
    try:
        got += [r.get("name") for r in json.loads((run / "keeper-preset.json").read_text(encoding="utf-8")).values()]
    except (OSError, ValueError, AttributeError):
        pass
    return list(dict.fromkeys(str(x) for x in got if x))


def read_fort(place: dict, since=None) -> dict:
    """All of one fort; `since`: only what was written from then on (deaths are judged by the whole journal)."""
    import death_ledger
    folder, run = Path(place["folder"]), Path(place.get("run") or Path(place["config"]).parent)
    every = list(jsonl(rotated(folder, "journal")))
    rows = [d for d in every if since is None or (when(d.get("time")) or datetime.max) >= since]
    out: dict = {"label": place["label"], "folder": str(folder), "rows": len(rows), "off": _config_off(place["config"], run), "broken_effects": {}}
    days = [d for d in (_day(r.get("date")) for r in rows) if d is not None]
    out["days"] = [min(days), max(days)] if days else None
    # a save loaded again plays its days twice: the years are the days walked forward
    walked, last = 0, None
    for d in days:
        if last is not None and 0 < d - last <= YEAR_DAYS:
            walked += d - last
        last = d
    out["years"] = round(walked / YEAR_DAYS, 2)
    out["deaths"] = [{"class": d["class"], "why": d["why"], "name": str(d["event"].get("name")), "killer": d["event"].get("killer"),
                      "cause": d["event"].get("cause"), "day": d["tick"] // DAY_TICKS if d["tick"] is not None else None}
                     for d in death_ledger.deaths(every, start=since)]
    _decisions([d for d in rows if d.get("kind") == "decision"], out)
    out["overdue"] = _built([d for d in rows if d.get("kind") == "built"])
    stops: dict = {}
    for d in rows:
        if d.get("kind") == "mission" and d.get("event") == "send":
            e = stops.setdefault(str(d.get("goal")), {"tried": 0, "stopped": 0, "why": Counter()})
            e["tried"] += 1
            if d.get("result") != "sent":
                e["stopped"] += 1
                e["why"][words_of(d.get("why"), quotes=True)] += 1
    out["kinds"] = dict(Counter(str(d["kind"]) for d in rows if d.get("kind")))
    out["presets"] = _presets(run, rows)
    out["missions"] = {k: {**v, "why": dict(v["why"].most_common(3))} for k, v in stops.items()}
    _keeper(place["logs"], since, out)
    _effects(folder, since, out)
    _states(folder, since, out)
    return out
