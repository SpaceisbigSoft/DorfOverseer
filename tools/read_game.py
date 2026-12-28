"""(0.115) A bench game read whole: one page of text and a JSON, from its results folder and its run folders.

    python tools/read_game.py <results folder> [<run folder, or a folder of them> ...] [--out FOLDER] [--long]

    <results folder>  Work\\gauntlet-0.110\\<time>-sixth: dangers.json, walls.json, hatch/, found.json, window.log
    <run folders>     DFBench-0.110\\logs\\scenario-runs (its scn-* of this game are picked by name and time) or scn-* folders.
                      None given: the ones the results name, where they still stand, and scenario-runs beside them.
    --out             where game-read.txt and game-read.json go (default: the results folder; without one: printed only)
    --long            nothing cut from the page

Plain Python 3, no packages, nothing of the overseer's imported (tools/read_years.py beside it alone): it reads games of older code too. It only reads, and a game
that was stopped, a file cut off in the middle or not there at all is said under "Missing", never an error.

What it knows better than a look at one file:
- a void scene's second go replaces the first in dangers.json, its dead with it: the journals and window.log still have them;
- a gauntlet's part had no `shut_out_days` before 0.115: then "at most", from the day the danger was first shut out to the end;
- "asked again, still being built" is a wait, not a refusal; both are counted, apart;
- AI seconds a game year are over ALL rows of perf.jsonl, second goes and plays alone too (sum of ms / sum of days);
- (0.116) a slow run is the machine's when every timer of the game's side was slower alike (a look of each watch, a report's every
  section, beside the game's other runs with as many people), ours when some alone were; a low FPS with usual timers is DF's own time.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))     # (python -I leaves it out)
import read_years as RY  # noqa: E402

DAY, YEAR_DAYS = 1200, 336
MONTHS = ("Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone", "Timber", "Moonstone", "Opal", "Obsidian")
RESULTS = ("dangers.json", "walls.json", "hatch", "found.json", "window.log")
OF_RUN = ("journal", "effects", "perf")                   # <fort>/<name>.jsonl, each with rotated ones before it
UNSEEN = Path(__file__).resolve().parent.parent / "docs" / "unseen.md"
SHUT_WANTED = 3.0                                         # days; a seal made just before the end proves nothing
RUN = re.compile(r"scn-(\d{14})-\w+$")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
VERDICTS = ("PASS", "FAIL", "VOID", "NOT PLAYED")


# --- reading, whatever is there -----------------------------------------------------------------------------

def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    return x if isinstance(x, list) else []


def _n(x) -> float:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x else 0


def text_of(path: Path) -> str | None:
    """The file's text, PowerShell's UTF-16 and a BOM too; None when it can't be read."""
    try:
        b = path.read_bytes()
    except OSError:
        return None
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "replace")
    return b.decode("utf-8-sig", "replace")


def json_of(path: Path, missing: list):
    """What a JSON file holds. Cut off in the middle: the whole `parts` or `runs` before the cut. None: nothing."""
    s = text_of(path)
    if s is None:
        missing.append(f"{path.name}: can't be read")
        return None
    try:
        return json.loads(s)
    except (ValueError, RecursionError):
        pass
    got, dec = [], json.JSONDecoder()
    m = re.search(r'"(parts|runs)"\s*:\s*\[', s)
    at = m.end() if m else len(s)
    while at < len(s):
        while at < len(s) and s[at] in " \r\n\t,":
            at += 1
        try:
            row, at = dec.raw_decode(s, at)
        except (ValueError, RecursionError):
            break
        got.append(row)
    missing.append(f"{path.name}: cut off in the middle" + (f", {len(got)} whole {m.group(1)} saved from it" if got else ", nothing of it read"))
    if not got:
        return None
    head = {k: v for k, v in re.findall(r'^\s?"(scenario|started|run_id|logs)"\s*:\s*"([^"]*)"', s, re.M)}
    return {**head, m.group(1): got, "cut": True}


def rows_of(folder: Path, stem: str, missing: list) -> list[dict]:
    """journal.2.jsonl, journal.1.jsonl, journal.old.jsonl, journal.jsonl: the oldest first; lines cut off are left out."""
    old = sorted((p for p in folder.glob(f"{stem}.*.jsonl") if p.name.split(".")[-2].isdigit()), key=lambda p: -int(p.name.split(".")[-2]))
    out = []
    for p in [*old, folder / f"{stem}.old.jsonl", folder / f"{stem}.jsonl"]:
        s = text_of(p) if p.is_file() else None
        bad = 0
        for line in (s or "").split("\n"):
            if line.strip():
                try:
                    d = json.loads(line)
                except (ValueError, RecursionError):
                    d = None
                if isinstance(d, dict):
                    out.append(d)
                else:
                    bad += 1
        if bad:
            missing.append(f"{folder.parent.parent.name}/{p.name}: {bad} line(s) cut off or not JSON")
    return out


def when(x) -> datetime | None:
    try:
        return datetime.fromisoformat(str(x)[:19].replace(" ", "T"))
    except ValueError:
        return None


def stamp(name: str) -> datetime | None:
    """The time in a folder's name: scn-20261225183543-fcd9, 20261225-183543-fourth."""
    m = re.search(r"(20\d{6})-?(\d{6})", name)
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S") if m else None
    except ValueError:
        return None


def date_words(tick, year) -> str:
    if not isinstance(tick, (int, float)) or isinstance(tick, bool) or not 0 <= tick < YEAR_DAYS * DAY:
        return "day unknown"
    day = int(tick) // DAY
    return f"{day % 28 + 1} {MONTHS[day // 28]} y{year}"


def plain(text, n=150) -> str:
    """A reason without its numbers and names: the same trouble reads the same."""
    s = re.sub(r'"[^"]{1,60}"', '"..."', " ".join(str(text if text is not None else "no reason given").split()))
    return NUMBER.sub("#", s)[:n]


def cut(text, n: int) -> str:
    s = " ".join(str(text).split())
    return s if len(s) <= n else s[:n - 3].rstrip() + "..."


# --- window.log ---------------------------------------------------------------------------------------------

def window(path: Path, start: datetime | None, missing: list) -> dict:
    """{"plays": [{name, go, alone, began, ended, verdict, why, notes}], "exits", "at"}: what the game's own window said."""
    s = text_of(path) if path.is_file() else None
    out: dict = {"plays": [], "exits": [], "at": None, "by_hand": []}
    if s is None:
        return out
    day, last, now = (start or datetime(2000, 1, 1)).replace(hour=0, minute=0, second=0), None, None
    for line in s.splitlines():
        m = re.match(r"\[(\d\d):(\d\d):(\d\d)\] ?(.*)", line)
        if not m:
            e = re.search(r"\bexit code (-?\d+)", line)
            if e:
                out["exits"].append(int(e.group(1)))
            continue
        t, body = timedelta(hours=int(m[1]), minutes=int(m[2]), seconds=int(m[3])), m[4]
        if last is not None and t < last - timedelta(hours=12):              # past midnight
            day += timedelta(days=1)
        last, out["at"] = t, day + t
        b = re.match(r"--- (?:(\d+) of (\d+): )?([\w:]+)( \(a second go\))?(?: again, (alone))?", body)
        if b and (b[1] or b[5]):
            now = {"name": b[3], "go": 2 if b[4] else 1, "alone": bool(b[5]), "n": int(b[1] or 0), "of": int(b[2] or 0), "began": day + t, "ended": None, "verdict": None, "why": "", "notes": []}
            out["plays"].append(now)
            continue
        v = re.match(r"([\w:]+): (" + "|".join(VERDICTS) + r")(?:: (.*))?$", body)
        if v and now and v[1] == now["name"]:
            now.update(ended=day + t, verdict=v[2].lower(), why=v[3] or "")
        elif now and now["ended"] is None:
            now["notes"].append(body.strip())
            if "by hand" in body:
                out["by_hand"].append(body.strip())
    counted = [p for p in out["plays"] if p["n"]]
    for p, after in zip(counted, [*counted[1:], None]):                       # (a new game counts from 1 again)
        if p["n"] < p["of"] and (after is None or after["n"] <= p["n"] and after["go"] == 1):
            missing.append(f"window.log: the game with {p['name']} ended after {p['n']} of its {p['of']} scenes")
    for p in out["plays"]:
        if p["verdict"] is None:
            missing.append(f"window.log: {p['name']}{' alone' if p['alone'] else ''} was begun at {p['began']:%H:%M} and has no verdict (stopped there?)")
    return out


def play_at(plays: list, t: datetime | None) -> dict | None:
    """The play a moment of the clock lies in: the last one begun."""
    got = [p for p in plays if t and p["began"] <= t]
    return got[-1] if got else None


# --- the results folder -------------------------------------------------------------------------------------

def shut_out(row: dict, name: str) -> dict | None:
    """How long the danger was kept out: {"days", "how": told | at most | never}."""
    v = row.get("shut_out_days")
    if isinstance(v, (int, float)):
        return {"days": v, "how": "told"}
    m = re.search(r"(?:shut out for only|stayed shut|shut out for) ([\d.]+) day", " ".join(map(str, _l(row.get("reasons")))))
    if m:
        return {"days": float(m[1].rstrip(".")), "how": "told"}
    sealed, days = _d(row.get("chain")).get("sealed"), row.get("days", row.get("game_days"))
    if "chain" not in row or not isinstance(days, (int, float)):
        return None
    if sealed is None:
        return {"days": 0, "how": "never"}
    return {"days": round(max(0.0, days - _n(sealed)), 2), "how": "at most"}


def scene_of(row: dict, file: str, play: str) -> dict:
    """One verdict: {name, outcome, why, play, ...} from a gauntlet's part, a run's own result or a batch's row."""
    name = str(row.get("name") or row.get("scenario") or "?")
    how, chain, first = _d(row.get("how")), _d(row.get("chain")), _d(row.get("first_go"))
    out = {"name": name, "outcome": str(row.get("outcome") or "?"), "why": [str(x) for x in _l(row.get("reasons"))], "file": file, "play": play,
           "days": row.get("days", row.get("played_days")), "at_day": row.get("at_day"), "minutes": row.get("minutes"), "run_id": row.get("run_id"),
           "dead": len(_l(row.get("deaths"))) if "deaths" in row else None, "by_cause": _d(row.get("deaths_by_cause")),
           "between": row.get("died_between"), "steps": {k: v for k, v in chain.items() if v is not None and k not in ("placed", "seen", "in_reach")},
           "settings": _d(row.get("settings")), "trouble": row.get("trouble"), "deaths": [x for x in _l(row.get("deaths")) if isinstance(x, dict)],
           "staged": {k: _d(row.get("staged")).get(k) for k in ("tick", "year") if _d(row.get("staged")).get(k) is not None}}
    if first:
        out["first_go"] = {"outcome": first.get("outcome"), "why": [str(x) for x in _l(first.get("reasons"))]}
    figures = []
    alarm, contact, refuge = _d(how.get("alarm")), _d(how.get("contact")), _d(how.get("refuge"))
    if alarm:
        figures.append(f"alarm after {alarm.get('after')} ticks, {alarm.get('outside')} outside")
    if contact:
        figures.append(f"first blow: {contact.get('together')} of ours, {contact.get('foes')} foes")
    if refuge and name.startswith("refuge"):
        figures.append(f"{refuge.get('most')} of {refuge.get('of')} hidden in the refuge")
    if _d(how.get("ends")):
        figures.append("ended by " + ", ".join(f"{k} {n}" for k, n in _d(how["ends"]).items()))
    if _d(how.get("credit")):                                                 # (0.118) what of the defence had them, or where they fell
        figures.append("had by " + ", ".join(f"{k} {n}" for k, n in _d(how["credit"]).items()))
    if name in ("beast_cavern", "beast_drop", "beast_choke") or name == "vampire":
        s = shut_out(row, name)
        out["shut_out"] = s
        if s and s["how"] != "never":
            figures.append(f"shut_out_days {s['days']}" + (" AT MOST (first shut out to the end; the file has no count)" if s["how"] == "at most" else ""))
        elif s:
            figures.append("shut_out_days 0: never seen shut out")
        if name == "beast_cavern" and out["outcome"] == "pass" and s and s["days"] < SHUT_WANTED and "resolved" not in out["steps"]:
            figures.append("A PASS WORTH LITTLE: shut out for less than three days")
    if isinstance(row.get("back_s"), (int, float)):
        figures.append(f"back after {row['back_s']} s")
    out["figures"] = figures
    return out


def results(folder: Path | None, missing: list) -> dict:
    out: dict = {"folder": str(folder) if folder else None, "scenes": [], "games": [], "runs": {}, "logs": [], "switches": {}, "window": None}
    if folder is None:
        missing.append("no results folder given: no verdicts, only what the runs' own logs say")
        return out
    # (0.117) a game with files of its own (the ninth: leaks/, cavern.json ...) and none of these was never asked for them
    old = any((folder / n).exists() for n in RESULTS[:-1]) or list(folder.glob("found-*.json"))
    own = not old and any(not p.name.startswith("game-read") for p in folder.rglob("*.json"))
    for n in RESULTS[-1:] if own else RESULTS:
        if not (folder / n).exists() and not (n == "found.json" and list(folder.glob("found-*.json"))):      # (0.115 on: a file a fort type)
            missing.append(f"{n}: not in the results folder (not played, or stopped before)")
    if (folder / "hatch").is_dir() and not list((folder / "hatch").rglob("*.json")):
        missing.append("hatch: no result in it")
    out["window"] = window(folder / "window.log", stamp(folder.name), missing)
    alones: dict = {}
    for p in sorted(folder.rglob("*.json")):
        if p.name.startswith("game-read"):
            continue
        d, file = json_of(p, missing), p.relative_to(folder).as_posix()
        if not isinstance(d, dict):
            continue
        if d.get("logs"):
            out["logs"].append(str(d["logs"]))
        if isinstance(d.get("runs"), list):                                   # a batch's list: each run wrote its own file too, if it got that far
            out["games"].append({"file": file, "kind": "batch", "outcome": None, "why": []})
            for r in map(_d, d["runs"]):
                name = str(r.get("scenario") or "?")
                if not any(q.stem.endswith(name) for q in p.parent.glob("*.json") if q != p):
                    out["scenes"].append(scene_of(r, file, "in a batch"))
            continue
        if "parts" in d:
            out["games"].append({"file": file, "kind": "gauntlet", "outcome": d.get("outcome"), "why": [str(x) for x in _l(d.get("reasons"))], "run_id": d.get("run_id"),
                                 "game_days": d.get("game_days"), "minutes": d.get("minutes"), "tracebacks": d.get("tracebacks"), "version": d.get("bridge_version"),
                                 "source": d.get("source"), "ended": d.get("ended"), "autosaves_left": d.get("autosaves_left"), "cut": bool(d.get("cut"))})
            if d.get("run_id"):
                out["runs"][str(d["run_id"])] = file
            for r in map(_d, _l(d["parts"])):
                s = scene_of(r, file, "in the gauntlet" if "kind" not in r else f"army after army, {r.get('variant')}")
                s["run_id"] = d.get("run_id")
                if "kind" in r:                                               # (0.118) the siege ground: a fort that held is `void` to the siege's own rule, a pass here
                    s["outcome"] = {"held": "pass", "breached": "pass", "fail": "fail"}.get(r["kind"], "void")
                    s["why"] = [f"{r['kind']}: {r.get('army') or 0} came, {r.get('killed') or 0} killed, {r.get('lost') or 0} of ours", *s["why"]]
                a = _d(r.get("alone"))
                if a:
                    s["alone"] = {"outcome": a.get("outcome"), "why": [str(x) for x in _l(a.get("reasons"))], "run_id": a.get("run_id"),
                                  "deaths": [x for x in _l(a.get("deaths")) if isinstance(x, dict)]}
                    if a.get("run_id"):
                        out["runs"].setdefault(str(a["run_id"]), f"{s['name']} alone")
                out["scenes"].append(s)
        elif "scenario" in d and "outcome" in d:
            s = scene_of(d, file, "alone, from the save before it" if "-alone-" in p.name else "in a game of its own")
            if d.get("run_id"):
                out["runs"][str(d["run_id"])] = f"{s['name']} alone" if "-alone-" in p.name else file
            if d.get("traceback"):
                s["trouble"] = [*_l(s["trouble"]), "the bench itself broke: " + str(d["traceback"]).strip().splitlines()[-1]]
            if "-alone-" in p.name:
                alones[str(d.get("run_id"))] = s
            else:
                out["scenes"].append(s)
        if _d(d.get("switches")):
            out["switches"][file] = d["switches"]
    for s in out["scenes"]:                                                   # an alone play's own file says more than the part's copy of it
        a = s.get("alone")
        if a and str(a.get("run_id")) in alones:
            a.update({k: v for k, v in alones.pop(str(a["run_id"])).items() if k in ("figures", "days", "shut_out")})
    out["scenes"] += alones.values()
    told = {(s["name"], a) for s in out["scenes"] for a in (False, True) if (s.get("alone") if a else True)}
    for p in out["window"]["plays"]:                                          # played, but in no file: the game was stopped
        if (p["name"], p["alone"]) not in told and p["go"] == 1:
            out["scenes"].append({"name": p["name"], "outcome": p["verdict"] or "no verdict", "why": [p["why"] or "begun, then the log ends"], "file": "window.log",
                                  "play": "alone" if p["alone"] else "in the gauntlet", "days": None, "at_day": None, "dead": None, "figures": [], "steps": {},
                                  "deaths": [], "settings": {}, "staged": {}, "between": None, "run_id": None, "trouble": None, "by_cause": {}})
    return out


# --- the run folders ----------------------------------------------------------------------------------------

def find_runs(given: list, res: dict, folder: Path | None, missing: list) -> list[Path]:
    got: dict = {}
    where = [Path(x) for x in given]
    if not where:
        for x in res["logs"]:
            p = Path(x)
            where += [q for q in (p, p.parent) if q.is_dir()]
    begin = stamp(folder.name) if folder else None
    end = None
    if folder and begin:
        try:
            later = sorted(t for q in folder.parent.iterdir() if q.is_dir() and q != folder and (t := stamp(q.name)) and t > begin)
        except OSError:
            later = []
        end = later[0] if later else None
    for w in where:
        if not w.is_dir():
            missing.append(f"{w}: no such folder")
            continue
        if RUN.search(w.name) or (w / "forts").is_dir():
            got.setdefault(w.name, w)
            continue
        inner = [p for p in sorted(w.iterdir()) if p.is_dir() and RUN.search(p.name)] or [p for p in sorted(w.glob("*/scn-*")) if p.is_dir()]
        for p in inner:
            t = stamp(p.name)
            if p.name in res["runs"] or begin is None or t and t >= begin - timedelta(minutes=2) and (end is None or t < end):
                got.setdefault(p.name, p)
    for r, what in res["runs"].items():
        if r not in got:
            missing.append(f"{r} ({what}): its run folder is not here: its dead, refusals, promises and speed are not in this page")
    if not got:
        missing.append("no run folder found: name DFBench-0.110\\logs\\scenario-runs as the second argument")
    return [got[k] for k in sorted(got)]


def _errors(folder: Path, out: dict) -> None:
    """The keeper's log: tracebacks, steps that failed, starts; and the errors' own file."""
    trace, failed, keepers, needs = Counter(), Counter(), [], {}
    logs = [folder / n for n in ("unattended.old.log", "unattended.log")]
    logs = [p for p in logs if p.is_file()] or [folder / "keeper-console.txt"]
    logs += [folder / n for n in ("overseer-errors.old.log", "overseer-errors.log")]
    for p in logs:
        left = 0
        for line in (text_of(p) or "").splitlines():
            if "Keeper starting" in line and (t := when(line[1:20])):
                keepers.append(t.timestamp())
            line = re.sub(r"^\[\d{4}-\d\d-\d\d[ T][\d:]+\]\s?", "", line)
            if "Traceback (most recent call last)" in line:
                if left:
                    trace["(its last line is cut off)"] += 1
                left = 60
            elif left:
                left -= 1
                m = re.match(r"\s*((?:\w+\.)*[A-Z]\w*(?:Error|Exception|Exit|Interrupt|Void|Broken)\b.*)", line)
                if m or not left:
                    trace[plain(m[1]) if m else "(its last line is cut off)"] += 1
                    left = 0
            m = re.search(r"\b(?:rule cycle failed|Step \w+ failed|rule \w+ failed|rule select failed)\b.{0,140}", line)
            if m and "Traceback" not in line:
                failed[plain(m[0], 170)] += 1
            if "NEEDS YOU: " in line:
                x = line.split("NEEDS YOU: ", 1)[1]
                needs.setdefault(plain(x), [cut(x, 260), 0])[1] += 1
            if "Overseer starting" in line:
                out["starts"] += 1
        if left:
            trace["(its last line is cut off)"] += 1
    s = _d(_d(json_of(folder / "standing.json", [])).get("_overseer")) if (folder / "standing.json").is_file() else {}
    for v in map(_d, s.values()):                                             # (a cycle that failed with its console gone is told here alone)
        if v.get("kind") == "failed" and not any(plain(v.get("text"), 40) in k for k in failed):
            t = v.get("first")
            clock = f" at {datetime.fromtimestamp(t):%H:%M:%S}" if isinstance(t, (int, float)) and 0 < t < 4e9 else ""
            born = any(isinstance(t, (int, float)) and 0 <= x - t < 15 for x in keepers)
            failed[cut(v.get("text"), 150) + clock + (" (as its keeper was ended: its console went with it)" if born else "")] += 1
    out["needs_you"] = sorted(needs.values(), key=lambda x: -x[1])
    out["tracebacks"], out["failed"] = dict(trace), dict(failed)


CALL = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\S* (\w+) (.*)$")


def _calls(folder: Path, out: dict) -> None:
    """bridge.log, its older copies too: answers that never came, Lua errors, and the calls the game stood still longest for."""
    old = sorted((p for p in folder.glob("bridge.log.*") if p.suffix[1:].isdigit()), key=lambda p: -int(p.suffix[1:]))
    lua, slow, late, other = Counter(), {}, [], Counter()
    for p in [*old, folder / "bridge.log"]:
        try:
            fh = p.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                m = CALL.match(line)
                if not m:
                    if "stack traceback" in line:
                        lua["(a stack without its first line)"] += 1
                    continue
                t, level, body = m[1], m[2], m[3]
                if "did not answer within" in body:
                    late.append([t, body.split(" -> ")[0][:60]])
                elif level == "ERROR":
                    other[plain(body)] += 1
                e = re.search(r"([\w./\\-]+\.lua:\d+: [^\"\\]{0,120})", body) if ".lua:" in body and level != "INFO" else None
                if e is None and level != "INFO":                             # (DFHack's own words, handed on as a refusal: a wrong call of ours)
                    x = re.search(r"(?:Cannot (?:read|write) field|attempt to (?:index|call|perform|compare|concatenate)|stack traceback)[^\"\\]{0,100}", body)
                    if x:
                        k = re.match(r'act \{"type":"(\w+)"', body)
                        lua[(k[1] + ": " if k else "") + plain(x[0])] += 1
                if e:
                    lua[e[1].replace("\\", "/").split("/")[-1][:140]] += 1
                ms = re.search(r"\((\d+)(?:\.\d+)? ms(?:, [\d.]+ ms in the game)?\)\s*$", body)
                if ms:
                    k = re.match(r'(?:act |batch of )?(?:\{"type":"(\w+)"(?:.*?"(?:kind|level|what|recipe)":"?([\w-]+))?|(\w[\w -]{0,30}))', body)
                    name = " ".join(x for x in (k[1] or k[3] or "?", k[2]) if x).split(" -")[0].strip() if k else "?"
                    if body.startswith("batch of "):
                        name = "a batch of orders"
                    q = slow.setdefault(name, [0, 0, 0, t])
                    q[0] += 1
                    q[1] += int(ms[1])
                    if int(ms[1]) > q[2]:
                        q[2], q[3] = int(ms[1]), t
    out["no_answer"], out["lua_errors"], out["bridge_errors"] = late, dict(lua), dict(other)
    out["slow_calls"] = [{"call": k, "n": v[0], "ms": v[1], "most": v[2], "at": v[3]} for k, v in sorted(slow.items(), key=lambda x: -x[1][2])[:14]]


def _decisions(rows: list, out: dict) -> None:
    acts: dict = {}
    same: dict = {}
    for d in rows:
        a, r = _d(d.get("action")), _d(d.get("result"))
        if d.get("kind") != "decision" or d.get("mode") == "dry-run" or not a.get("type") or not r:
            continue
        name = " ".join(str(x) for x in (a["type"], a.get("kind") if a["type"] == "defence_work" else None, a.get("recipe")) if x)
        q = acts.setdefault((str(d.get("rule") or "?"), name), {"asked": 0, "done": 0, "waits": 0, "refused": 0, "why": Counter(), "row": 0, "most": 0, "last": None, "sample": {}})
        q["asked"] += 1
        if r.get("ok") is True:
            q["done"], q["row"], q["last"] = q["done"] + 1, 0, None
            got = r.get("assigned") if isinstance(r.get("assigned"), list) else []           # the same dwarf given the same work each day
            w = same.setdefault((name, json.dumps({k: v for k, v in a.items() if k != "type"}, sort_keys=True, default=str)[:160], json.dumps(got, ensure_ascii=False)[:120] if got else ""), [0, 0])
            w[0] += 1
            w[1] += r.get("nothing_to_do") is True or r.get("already") is True
            continue
        why = plain(r.get("error"))
        q["waits" if r.get("waiting") is True else "refused"] += 1
        q["why"][why] += 1
        q["sample"].setdefault(why, cut(r.get("error") or "no reason given", 150))
        q["row"] = q["row"] + 1 if why == q["last"] else 1
        q["last"], q["most"] = why, max(q["most"], q["row"])
    out["same"] = [{"action": k[0], "target": k[1], "to": k[2], "n": v[0], "nothing": v[1]} for k, v in sorted(same.items(), key=lambda x: -x[1][0]) if v[0] >= 8 or k[2] and v[0] >= 4][:20]
    out["asks"] = [{"rule": k[0], "action": k[1], **{x: v[x] for x in ("asked", "done", "waits", "refused")}, "in_a_row": v["most"],
                    "why": [[v["sample"][w], n] for w, n in v["why"].most_common(4)]} for k, v in acts.items()]


def abs_tick(year, tick) -> int | None:
    return year * YEAR_DAYS * DAY + tick if isinstance(year, int) and isinstance(tick, (int, float)) else None


BACK_TICKS = 200                 # the first look after a save is loaded comes so long after the save's own moment


def _deaths(rows: list, out: dict) -> None:
    seen, got, last, fresh = set(), [], None, []        # (fresh: told since the last dated line, so perhaps of the save just loaded)
    for d in rows:
        e = _d(d.get("event"))
        t = abs_tick(_d(d.get("date")).get("year"), _d(d.get("date")).get("tick"))
        if t is not None:
            if last is not None and t < last:
                # a save loaded back: what came after it has not happened. (28 Dec, 16 Sandstone 259: Datan told dead at 253274, the save's
                # game was first seen again at 253352, and Datan lay in hospital a day later)
                for x in [x for x in got if x not in fresh]:
                    at = abs_tick(x["year"], x["tick"])
                    if at is not None and at > t:
                        got.remove(x)
                        seen.discard(str(x["id"] if x["id"] is not None else (x["name"], x["tick"])))
                    elif at is not None and at > t - BACK_TICKS:
                        x["undone"] = True
            last, fresh = t, []
        if d.get("kind") != "event" or e.get("kind") != "death" or e.get("animal") is True or e.get("hostile") is True or e.get("own_civ") is not True \
                or e.get("again") or e.get("rest"):
            continue
        i = e.get("unit_id") if e.get("unit_id") is not None else (e.get("name"), e.get("tick"))
        if str(i) in seen:                                                    # (an overseer started again tells its first events once more)
            continue
        seen.add(str(i))
        got.append({"id": e.get("unit_id"), "name": str(e.get("name")), "cause": e.get("cause"), "killer": e.get("killer"), "killer_kind": e.get("killer_kind"),
                    "at": [e.get("x"), e.get("y"), e.get("z")], "tick": e.get("tick"), "year": e.get("year"), "date": date_words(e.get("tick"), e.get("year")),
                    "mood": e.get("mood"), "patient": bool(e.get("patient")), "conflict": e.get("conflict"), "time": d.get("time")})
        fresh.append(got[-1])
    out["deaths"] = got


def _promises(rows: list, out: dict) -> None:
    n, bad = Counter(), {}
    for d in rows:
        if d.get("kind") != "effect":
            continue
        v = str(d.get("verdict"))
        n[v] += 1
        if v in ("never", "undone"):
            q = bad.setdefault((str(d.get("action")), str(d.get("what"))), {"never": 0, "undone": 0, "asked": 0, "class": d.get("class"), "rules": set(), "target": d.get("target")})
            q[v] += 1
            q["asked"] += int(_n(d.get("asked"))) or 1
            q["rules"].add(str(d.get("rule")))
    out["promises"] = dict(n)
    out["broken_promises"] = [{"action": k[0], "what": k[1], **v, "rules": sorted(v["rules"])} for k, v in bad.items()]


def _speed(rows: list, out: dict) -> None:
    rows = [r for r in rows if _n(r.get("days")) > 0 and isinstance(r.get("ai_ms"), (int, float))]
    sec, most = Counter(), {}
    for r in rows:
        for x in _l(r.get("sections")) or _l(r.get("slow")):
            if isinstance(x, list) and len(x) >= 2:
                sec[str(x[0])] += _n(x[1])
                most[str(x[0])] = max(most.get(str(x[0]), 0), _n(x[1]))
    lua = [_n(x) for r in rows for x in _l(r.get("lua_mb"))]
    out["perf_rows"] = rows                                         # (0.116) for paces(); not in the JSON
    out["speed"] = {"days": round(sum(r["days"] for r in rows), 2), "ai_ms": sum(r["ai_ms"] for r in rows), "rows": len(rows), "lua_mb_most": max(lua, default=None),
                    **{k: sum(_n(r.get(k)) for r in rows) for k in ("wait_ms", "save_ms", "reports_ms", "game_ms", "wall_s")},
                    "sections": {k: [round(v), most[k]] for k, v in sec.items()}}


# --- (0.116) the machine or our code: the game's own timers beside those of its other runs --------------------
# In the game of 0.115 the six dangers cost 1.9 times what they should have; its watches, sections and saves were all twice as slow from
# the first report to the last, and the same save under the same code was quick again two minutes later: the machine.

PACE_SLOW, PACE_ALIKE, PACE_CLOCKS, PACE_ROWS = 1.4, 0.7, 4, 3      # times slower; share of the timers that must be; timers and rows needed
BY_DESIGN = {"arrivals_leash", "scan_entrances", "dismiss_alerts"}     # (0.119) drawn anew every few days, done each time: no word on the page
PACE_NEAR, PACE_YARD = 12, 1.2                                      # the fort's own rows before and after a slow stretch; the yardstick's least rise
FPS_LOW = 0.6                                                       # of the cap


def _middle(x) -> float:
    x = sorted(x)
    return x[len(x) // 2] if len(x) % 2 else (x[len(x) // 2 - 1] + x[len(x) // 2]) / 2


def _band(pop) -> int:
    """Forts of like size: 4-7, 8-15, ... 64-127 people (a look costs by the people it looks at)."""
    return int(_n(pop)).bit_length()


def clocks(rows: list) -> list[dict]:
    """Each perf row's timers: ms a look of each watch, ms a report of each section, the overseer's own yardstick."""
    out, before = [], {}
    for r in rows:
        now = {str(t.get("name")): (_n(t.get("ms")), _n(t.get("n"))) for t in _l(_d(r.get("watches")).get("top")) if isinstance(t, dict)}
        c = {}
        for k, (ms, n) in now.items():
            m0, n0 = before.get(k, (0, n))
            if n - n0 >= 10 and ms > m0:
                c["watch " + k] = (ms - m0) / (n - n0)
        reports = sum(_n(r.get(k)) for k in ("full", "day", "pulse"))
        for x in _l(r.get("sections")):
            if reports and isinstance(x, list) and len(x) >= 2 and _n(x[1]) > 0:
                c[str(x[0])] = x[1] / reports
        if _n(r.get("yard_ms")) > 0:
            c["yardstick"] = r["yard_ms"]
        before = now
        out.append(c)
    return out


def paces(runs: dict) -> dict:
    """{run: its perf rows} -> {run: how fast its machine was and what alone was slow}. A timer's usual cost is that of the
    quicker runs (the lower quarter of the runs' middles) among the OTHER runs with as many people."""
    seen: dict = {}                                                 # (band, timer) -> {run: [cost]}
    timed = {i: clocks(rows) for i, rows in runs.items()}
    for i, rows in runs.items():
        for r, c in zip(rows, timed[i]):
            for k, v in c.items():
                seen.setdefault((_band(r.get("pop")), k), {}).setdefault(i, []).append(v)
    mids = {k: {i: _middle(v) for i, v in q.items() if len(v) >= PACE_ROWS} for k, q in seen.items()}
    return {i: _pace(i, rows, timed[i], mids) for i, rows in runs.items()}


def _pace(i: str, rows: list, timed: list, mids: dict) -> dict:
    looks = []
    for r, c in zip(rows, timed):
        base = {k: sorted(v for j, v in mids.get((_band(r.get("pop")), k), {}).items() if j != i) for k in c}
        base = {k: v[(len(v) - 1) // 4] for k, v in base.items() if v}
        ratio = {k: c[k] / base[k] for k in base if base[k] > 0}
        y = ratio.pop("yardstick", None)
        pace = _middle(ratio.values()) if len(ratio) >= PACE_CLOCKS else None
        alike = pace is not None and pace >= PACE_SLOW and sum(v >= PACE_SLOW for v in ratio.values()) >= PACE_ALIKE * len(ratio)
        looks.append({"r": r, "c": c, "base": base, "ratio": ratio, "y": y, "pace": pace, "alike": alike})
    grown = _grown(looks)
    marks, extra, yard, usual_ms = [], Counter(), [], 0.0
    for n, q in enumerate(looks):
        r, c, base, ratio, y, pace, alike = (q[k] for k in ("r", "c", "base", "ratio", "y", "pace", "alike"))
        dear, alike = alike, alike and n not in grown               # (`dear`: alike in every timer, whoever is to blame: no section alone)
        cap, fps = _n(r.get("cap")), r.get("fps")
        low = isinstance(fps, (int, float)) and cap > 0 and fps < FPS_LOW * cap
        marks.append({"time": str(r.get("time") or "")[11:16], "pace": pace, "machine": alike, "game": low and pace is not None and not alike, "grown": n in grown})
        if alike and y is not None:
            yard.append(y)
        usual_ms += r["ai_ms"] / (pace if alike else 1)
        reports = sum(_n(r.get(k)) for k in ("full", "day", "pulse"))
        for k in ratio:                                             # what is left when the machine's part is taken off
            if not k.startswith("watch "):
                extra[k] += (c[k] / (pace if dear else 1) - base[k]) * reports
    known = [m for m in marks if m["pace"] is not None]
    slow = [m for m in known if m["machine"]]
    days = sum(r["days"] for r in rows)
    return {"compared": len(known), "rows": len(marks), "pace": round(_middle(m["pace"] for m in known), 2) if known else None,
            "machine": _stretches(marks, "machine"), "machine_rows": len(slow), "machine_pace": round(_middle(m["pace"] for m in slow), 2) if slow else None,
            "yardstick": round(_middle(yard), 2) if yard else None,
            "game": _stretches(marks, "game"), "grown": _stretches(marks, "grown"), "s_a_year_usual": round(usual_ms / days * YEAR_DAYS / 1000) if days else None,
            "alone": [[k, round(v / days)] for k, v in extra.most_common(3) if days and v / days >= 50]}


def _grown(looks: list) -> set:
    """(0.119) The rows as dear as a slow machine's beside the other runs, but not beside the fort's own rows just before and after: it
    grew (the Monastery of 28 Dec, 58 to 68 people at 03:14, came into the group of 64 to 127, whose quicker runs are smaller forts),
    or the group's others are cheap ones. Slow from first to last, with no such rows to set it beside: the yardstick's word, where it has one."""
    out, n = set(), 0
    while n < len(looks):
        if not looks[n]["alike"]:
            n += 1
            continue
        end = n                                                     # (one row between two doesn't part them, as in _stretches)
        while end + 1 < len(looks) and any(q["alike"] for q in looks[end + 1:end + 3]):
            end += 1
        inside = [q for q in looks[n:end + 1] if q["alike"]]
        near = [q for q in looks[max(0, n - PACE_NEAR):n] + looks[end + 1:end + 1 + PACE_NEAR] if not q["alike"] and q["c"]]
        yard = [q["y"] for q in inside if q["y"] is not None]
        if len(near) >= PACE_ROWS:
            def step(k):
                a, b = [q["c"][k] for q in inside if k in q["c"]], [q["c"][k] for q in near if k in q["c"]]
                return _middle(a) / _middle(b) if a and b and _middle(b) > 0 else None
            steps = [x for x in (step(k) for k in {k for q in inside for k in q["ratio"]}) if x is not None]
            y = step("yardstick")
            own = bool(steps) and _middle(steps) >= PACE_SLOW and (y is None or y >= PACE_YARD)
        else:
            own = not yard or _middle(yard) >= PACE_YARD
        if not own:
            out.update(range(n, end + 1))
        n = end + 1
    return out


def _stretches(marks: list, key: str) -> list:
    """[[from, to, rows]] of at least PACE_ROWS marked rows; one row between two that isn't marked doesn't part them."""
    out, run = [], []
    for n, m in enumerate(marks):
        if m[key]:
            if run and n - run[-1] > 2:
                out.append(run)
                run = []
            run.append(n)
    out.append(run)
    return [[marks[q[0]]["time"], marks[q[-1]]["time"], len(q)] for q in out if len(q) >= PACE_ROWS]


def pace_words(p: dict) -> str:
    """What the page says of a run's pace; "" when there is nothing to say."""
    if not p["compared"]:
        return "the machine's pace not known: no other run of this game with as many people to set it beside" if p["rows"] >= PACE_ROWS else ""
    at = lambda q: ", ".join(f"{a}-{b}" for a, b, _n_rows in q[:4]) + (f" and {len(q) - 4} more" if len(q) > 4 else "")  # noqa: E731
    out = []
    if p["machine"]:
        out.append(f"THE MACHINE was slow {at(p['machine'])}: every timer alike, {p['machine_pace']} times the usual"
                   + (f" (the overseer's own yardstick {p['yardstick']} times)" if p["yardstick"] else "")
                   + f"; at the usual pace about {p['s_a_year_usual']} s a game year")
    if p.get("grown"):
        out.append(f"dearer than the other forts of its size in every timer alike, with no jump of its own: the fort, not the machine: {at(p['grown'])}")
    if p["alone"]:
        out.append("slower alone, ms a day over the usual: " + ", ".join(f"{k} {v}" for k, v in p["alone"]))
    if p["game"]:
        out.append(f"the game itself slow, our timers as usual: {at(p['game'])}")
    return "; ".join(out)


def processes(runs: dict) -> dict:
    """(0.119) {run: its perf rows} -> {run: how fast DF's own process ran}, by the fixed piece of Lua work the game times once a day
    (lua_yard_ms: the same in every fort, so all runs are set beside each other). `times`: against a quick process, the least of the
    runs' lower quarters. {} for a run without such rows (a game before 0.119)."""
    marked = {i: [(str(r.get("time") or "")[11:16], _n(r.get("lua_yard_ms"))) for r in rows if _n(r.get("lua_yard_ms")) > 0] for i, rows in runs.items()}
    usual = min((sorted(v for _t, v in q)[(len(q) - 1) // 4] for q in marked.values() if len(q) >= PACE_ROWS), default=None)
    out = {}
    for i, q in marked.items():
        v = sorted(x for _t, x in q)
        out[i] = {} if not v else {"rows": len(v), "middle": round(_middle(v), 3), "least": v[0], "most": v[-1], "times": round(_middle(v) / usual, 2) if usual else None,
                                   "slow": _stretches([{"time": t, "slow": usual is not None and x >= PACE_SLOW * usual} for t, x in q], "slow")}
    return out


def process_words(p: dict) -> str:
    if not p:
        return ""
    slow = ", ".join(f"{a}-{b}" for a, b, _n_rows in p["slow"][:4]) + (f" and {len(p['slow']) - 4} more" if len(p["slow"]) > 4 else "")
    return (f"DF's own process (lua_yard_ms, fixed work timed in the game): {p['middle']} ms in the middle, {p['least']} to {p['most']}, {p['rows']} rows"
            + (f", {p['times']} times the quickest run's" if p["times"] else "") + (f"; THE PROCESS RAN SLOW {slow}" if slow else ""))


LOADS = re.compile(r"(AI (?:refuge|cell)[^:]*: \d+ to \d+ .*|the refuge is not filled yet.*)")


def read_run(folder: Path, missing: list) -> dict:
    out: dict = {"id": folder.name, "folder": str(folder), "starts": 0, "forts": []}
    names = Counter()
    rows = defaultdict(list)
    forts = sorted(p for p in (folder / "forts").glob("*") if p.is_dir()) if (folder / "forts").is_dir() else []
    if not forts:
        missing.append(f"{folder.name}: no fort's log in it (a play without the overseer, or stopped before it began)")
    stores, notes = [], []
    for f in forts:
        out["forts"].append(f.name)
        for stem in OF_RUN:
            got = rows_of(f, stem, missing)
            if not got:
                missing.append(f"{folder.name}: no {stem}.jsonl" if not (f / f"{stem}.jsonl").exists() else f"{folder.name}: {stem}.jsonl holds nothing")
            rows[stem] += got
        for n in ("notes.old.log", "notes.log"):
            for line in (text_of(f / n) or "").splitlines() if (f / n).is_file() else ():
                notes.append(line)
                m = LOADS.search(line)
                if m:
                    d = re.match(r"\[([^\]]*)\]", line)
                    stores.append([d[1] if d else "", m[1]])
    if not (folder / "bridge.log").is_file():
        missing.append(f"{folder.name}: no bridge.log")
    out["stores"] = stores
    _decisions(rows["journal"], out)
    _deaths(rows["journal"], out)
    _promises(rows["effects"], out)
    _speed(rows["perf"], out)
    _errors(folder, out)
    _calls(folder, out)
    if _d(json_of(folder / "firsts-run.json", []) if (folder / "firsts-run.json").is_file() else None).get("feature") == "found":
        out["first_year"] = RY.marks(rows["journal"], rows_of(folder, "firsts-watch", missing), notes)
    staged: list = []
    for d in rows["journal"]:
        k = str(d.get("kind"))
        names[k] += 1
        q = _d(d.get("staged"))
        if k == "scenario" and q.get("op") and q["op"] not in ("save", "tidy", "hurry"):
            staged.append([str(q["op"]), str(d.get("time"))])
        if k == "decision" and d.get("mode") != "dry-run" and _d(d.get("result")).get("ok") is True:
            for x in {str(d.get("rule")), str(_d(d.get("action")).get("type"))}:
                names["done " + x] += 1
    out["names"], out["staged"] = dict(names), staged
    span = [t for t in (when(d.get("time")) for d in rows["journal"]) if t]
    out["span"] = [min(span).isoformat(), max(span).isoformat()] if span else None
    c = _d(json_of(folder / "scenario-config.json", missing)) if (folder / "scenario-config.json").is_file() else {}
    off_on = _d(json_of(folder / "bench-config.json", [])) if (folder / "bench-config.json").is_file() else {}
    out["config"] = {**{k: v for k, v in off_on.items() if k in ("switches_on", "switches_off") and v}, **c}
    return out


# --- what of docs/unseen.md this game showed ----------------------------------------------------------------

def unseen(path: Path, scenes: list, runs: list, switches: dict, missing: list) -> list[dict]:
    """The rows this game touched. "shown": a scene of the row had a verdict (its switch on, if the row is one), or something the
    row names was done, or is a kind of line in the journal. "touched": played void, or its switch off. The rest: no word."""
    s = text_of(path)
    if s is None:
        missing.append(f"{path}: not there, so no word on which of its rows this game showed")
        return []
    on = set()
    for x in [*switches.values(), *(r["config"] for r in runs), *(q["settings"] for q in scenes)]:
        x = _d(x)
        on |= {str(y) for y in _l(x.get("on")) + _l(x.get("switches_on"))}
        on |= {k for k, v in {**x, **_d(x.get("settings"))}.items() if v is True}
    names: Counter = Counter()
    for r in runs:
        names.update(r["names"])
    by_scene = defaultdict(list)
    for q in scenes:
        by_scene[q["name"].split(":")[0]].append(q["outcome"])
        if q.get("alone"):
            by_scene[q["name"].split(":")[0]].append(str(q["alone"]["outcome"]) + " alone")
    out, head, columns = [], "", []
    for line in s.splitlines():
        if line.startswith("## "):
            head, columns = line[3:].strip(), []
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not columns:
            columns = cells
            continue
        if set("".join(cells)) <= set("-: ") or head.startswith("The games"):
            continue
        words = {w for t in re.findall(r"`([^`]+)`", line) for w in re.findall(r"[a-z][a-z0-9_]*", t.split("(")[0])}
        cell = cells[1] if cells[0].isdigit() and len(cells) > 1 else cells[0]
        switch = [w for w in re.findall(r"`(\w+)`", cells[0]) if head.startswith("Switches")]
        told = [f"{w}: {', '.join(by_scene[w])}" for w in sorted(words) if w in by_scene]
        done = [f"{w} {'done' if 'done ' + w in names else 'in the journal'} {names.get('done ' + w) or names[w]}x"
                for w in sorted(words) if "_" in w and ("done " + w in names or w in names) and w not in by_scene and w not in switch]
        valid = any(o.split()[0] in ("pass", "fail") for w in words for o in by_scene.get(w, ()))
        if not told and not done and not set(switch) & on:
            continue
        shown = (valid or bool(done) and not told) and (not switch or bool(set(switch) & on))
        out.append({"section": head, "row": cut(cell.replace("`", ""), 110), "shown": shown, "by": told + done,
                    "note": "its switch was off" if switch and not set(switch) & on else "" if shown else "played void" if told else "switch on, nothing seen"})
    return out


# --- all together -------------------------------------------------------------------------------------------

def add_up(rows: list, key, fields) -> list[dict]:
    """Rows of several runs added up under one key."""
    out: dict = {}
    for r in rows:
        k = tuple(str(r.get(x)) for x in key)
        q = out.setdefault(k, {**r, **{f: 0 for f in fields}, "in_a_row": 0, "why": Counter()})
        for f in fields:
            q[f] += _n(r.get(f))
        q["in_a_row"] = max(q["in_a_row"], _n(r.get("in_a_row")))
        for w, n in _l(r.get("why")):
            q["why"][w] += n
    return [{**q, "why": [list(x) for x in q["why"].most_common(4)]} for q in out.values()]


def place_deaths(res: dict, runs: list) -> list[dict]:
    """Every death of a citizen once, with the scene it fell in; what a journal lacks is taken from the results."""
    out = []
    plays = _d(res["window"]).get("plays") or []
    label = {r: w for r, w in res["runs"].items()}
    for r in runs:
        what = label.get(r["id"], "")
        alone = what[:-6] if what.endswith(" alone") else None
        for d in r["deaths"]:
            t, scene = when(d["time"]), None
            if alone:
                scene = alone + ", played alone"
            else:
                for s in res["scenes"]:
                    q = s["staged"]
                    if s["run_id"] == r["id"] and q and abs_tick(d["year"], d["tick"]) is not None and abs_tick(q.get("year"), _n(q.get("tick"))) is not None \
                            and 0 <= abs_tick(d["year"], d["tick"]) - abs_tick(q["year"], _n(q.get("tick"))) <= _n(s["days"]) * DAY + DAY // 4:
                        scene = s["name"] + (", second go" if s.get("first_go") else "")
                begun = stamp(r["id"])
                mine = [p for p in plays if not p["alone"] and begun and p["began"] >= begun]
                if scene is None and mine and what and t:
                    p = play_at(mine, t)
                    if p is None:
                        scene = f"while the fort was made ready for {mine[0]['name']}"
                    else:                                                     # (the journal tells a death a cycle after it)
                        go = ", first go" if any(x["name"] == p["name"] and x["go"] > p["go"] for x in mine) else ""
                        named = any("death" in n and f"id {d['id']}," in n for n in p["notes"])
                        scene = p["name"] + go if named else f"about {p['name']}{go}, not counted by it"
            out.append({**d, "run": r["id"], "scene": scene or (what or "scene unknown")})
    known = {(d["run"], str(d["id"])) for d in out}
    for s in res["scenes"]:
        for rows, run in ((s["deaths"], s["run_id"]), (_l(_d(s.get("alone")).get("deaths")), _d(s.get("alone")).get("run_id"))):
            for d in rows:
                if (run, str(d.get("id"))) in known:
                    continue
                known.add((run, str(d.get("id"))))
                out.append({"id": d.get("id"), "name": str(d.get("name")), "cause": d.get("cause"), "killer": d.get("killer"), "at": None, "date": f"day {d.get('day')} of it",
                            "run": run, "scene": s["name"], "from": "the result file alone", "mood": None, "patient": False, "tick": None, "year": None})
    return out


def read(folder, given=(), unseen_file: Path = UNSEEN) -> dict:
    missing: list = []
    folder = Path(folder) if folder else None
    given = list(given)
    if folder is not None and not folder.is_dir():
        missing.append(f"{folder}: no such folder")
        folder = None
    elif folder is not None and not any((folder / n).exists() for n in RESULTS) and (
            RUN.search(folder.name) or (folder / "forts").is_dir() or any(RUN.search(p.name) for p in folder.iterdir())):
        given, folder = [folder, *given], None                                # (runs alone were given)
    res = results(folder, missing)
    runs = []
    for p in find_runs(given, res, folder, missing):
        try:
            runs.append(read_run(p, missing))
        except Exception as e:  # noqa: BLE001  (one bad folder never costs the page)
            missing.append(f"{p.name}: not read ({type(e).__name__}: {cut(e, 120)})")
    asks = add_up([a for r in runs for a in r["asks"]], ("rule", "action"), ("asked", "done", "waits", "refused"))
    bad = add_up([b for r in runs for b in r["broken_promises"]], ("action", "what"), ("never", "undone", "asked"))
    verdicts = Counter()
    for r in runs:
        verdicts.update(r["promises"])
    for r in runs:                                                            # no result names this run: what its own log says was staged
        for op, t in () if r["id"] in res["runs"] else r["staged"]:
            res["scenes"].append({"name": op, "outcome": "no verdict", "why": [f"staged by {t[11:16]}, says the run's log; no result file names this run"], "file": r["id"],
                                  "play": f"in {r['id']}", "days": None, "at_day": None, "dead": None, "figures": [], "steps": {}, "deaths": [], "settings": {},
                                  "staged": {}, "between": None, "run_id": r["id"], "trouble": None, "by_cause": {}})
    try:
        rows = unseen(Path(unseen_file), res["scenes"], runs, res["switches"], missing)
    except Exception as e:  # noqa: BLE001
        rows = []
        missing.append(f"{unseen_file}: not read ({type(e).__name__}: {cut(e, 100)})")
    w = _d(res["window"])
    plays = [{**p, "began": p["began"].isoformat(), "ended": p["ended"].isoformat() if p["ended"] else None} for p in w.get("plays", ())]
    return {"folder": str(folder) if folder else None, "games": res["games"], "switches": res["switches"], "scenes": res["scenes"], "timeline": plays,
            "exits": w.get("exits") or [], "by_hand": w.get("by_hand") or [], "deaths": place_deaths(res, runs),
            "refusals": sorted((a for a in asks if a["refused"] or a["waits"]), key=lambda a: (-a["refused"], -a["waits"], a["rule"])),
            "actions": {"asked": sum(a["asked"] for a in asks), "done": sum(a["done"] for a in asks), "waits": sum(a["waits"] for a in asks),
                        "refused": sum(a["refused"] for a in asks)},
            "promises": dict(verdicts), "broken_promises": sorted(bad, key=lambda b: (-(b["never"] + b["undone"]), b["action"])),
            "speed": speed(runs, res["runs"]), "unseen": rows, "missing": list(dict.fromkeys(missing)),
            "runs": [{k: v for k, v in r.items() if k not in ("asks", "broken_promises", "deaths", "names", "perf_rows")} | {"what": res["runs"].get(r["id"], "")} for r in runs]}


def speed(runs: list, what: dict) -> dict:
    def year(q):
        return round(sum(r["speed"]["ai_ms"] for r in q) / d * YEAR_DAYS / 1000) if (d := sum(r["speed"]["days"] for r in q)) else None

    days = sum(r["speed"]["days"] for r in runs)
    sec: dict = {}
    for r in runs:
        for k, (ms, most) in r["speed"]["sections"].items():
            q = sec.setdefault(k, [0, 0])
            q[0], q[1] = q[0] + ms, max(q[1], most)
    yard = {r["id"]: sorted(_n(x.get("yard_ms")) for x in r["perf_rows"] if _n(x.get("yard_ms")) > 0) for r in runs}
    pace = paces({r["id"]: r["perf_rows"] for r in runs})
    process = processes({r["id"]: r["perf_rows"] for r in runs})
    calls: dict = {}
    for r in runs:
        for c in r["slow_calls"]:
            if c["most"] >= 1000 and (c["call"] not in calls or calls[c["call"]]["most"] < c["most"]):
                calls[c["call"]] = {**c, "run": r["id"]}
    return {"s_a_year": year(runs), "days": round(days, 1),
            "runs": [{"run": r["id"], "what": what.get(r["id"], ""), "s_a_year": year([r]), "days": r["speed"]["days"],
                      **{k + "_a_day": round(r["speed"][k] / r["speed"]["days"]) if r["speed"]["days"] else None for k in ("wait_ms", "save_ms")},
                      "lua_mb_most": r["speed"]["lua_mb_most"], "pace": pace[r["id"]], "process": process[r["id"]],
                      "yard_ms": {"rows": len(y), "middle": round(_middle(y), 2), "least": y[0], "most": y[-1]} if (y := yard[r["id"]]) else None} for r in runs],
            "sections": [{"section": k, "ms_a_day": round(v[0] / days, 1) if days else None, "most": v[1]} for k, v in sorted(sec.items(), key=lambda x: -x[1][0])[:12]],
            "slow_calls": sorted(calls.values(), key=lambda c: -c["most"])[:8]}


# --- the page -----------------------------------------------------------------------------------------------

def page(g: dict, long: bool = False) -> str:
    out: list = []
    say = out.append

    def some(rows, n):
        rows = list(rows)
        shown = rows if long else rows[:n]
        for r in shown:
            say(r)
        if len(rows) > len(shown):
            say(f"  ... {len(rows) - len(shown)} more in the JSON")

    say(f"GAME READ: {Path(g['folder']).name if g['folder'] else 'run folders alone'}, {len(g['runs'])} run(s), {g['speed']['days']} game days, "
        f"{len(g['deaths'])} of the fort's dead")
    n = Counter(s["outcome"] for s in g["scenes"])
    say("Verdicts: " + (", ".join(f"{k} {v}" for k, v in sorted(n.items())) or "none"))
    for x in g["games"]:
        say(f"  {x['file']}: {str(x['outcome'] or x['kind']).upper()}" + (" (cut off)" if x.get("cut") else "") + (f": {cut('; '.join(x['why']), 260)}" if x["why"] else ""))
    for f, x in g["switches"].items():
        say(f"  switches in {f}: {json.dumps(x)[:200]}")

    say("\nSCENES  (void: the danger could not be put to the test, no word on the fort; fail: the fort failed)")
    kinds = {r["id"]: _d(r.get("first_year")).get("type") for r in g["runs"]}
    for s in g["scenes"]:
        a = s.get("alone")
        name = s["name"] + (f" ({kinds[s['run_id']]})" if s["name"] == "found" and kinds.get(s["run_id"]) else "")
        head = f"  {name:14} {s['outcome'].upper():10} {s['play']}" + (f", {s['days']} days" if s["days"] is not None else "") \
            + (f", from game day {s['at_day']}" if s["at_day"] is not None else "") + (f", {s['dead']} dead" if s["dead"] else "")
        say(head + (" (its second go; the first: " + str(s["first_go"]["outcome"]) + ")" if s.get("first_go") else ""))
        say("      " + cut("; ".join(s["why"]) or "no reason given", 10_000 if long else 260))
        if s["figures"]:
            say("      " + "; ".join(s["figures"]))
        if a:
            say(f"      played again ALONE: {str(a['outcome']).upper()}: " + cut("; ".join(a["why"]), 10_000 if long else 220))
            if a.get("figures"):
                say("        " + "; ".join(a["figures"]))
        if s.get("trouble"):
            say("      trouble: " + cut(s["trouble"], 300))
    if g["by_hand"] or any(r["stores"] for r in g["runs"]):
        say("  Loads into the refuge and the cells:")
        rows = [f"    {r['what'] or r['id']}, {d}: {cut(t, 10_000 if long else 230)}" for r in g["runs"] for d, t in r["stores"]]
        if not any(" to " in t and "in a day" in t for r in g["runs"] for _d0, t in r["stores"]):
            say("    which ordered loads came can't be told: the log has no daily line (\"AI refuge drink: 136 to 94 ...\", new in 0.114)")
        some(rows, 10)
        for x in g["by_hand"]:
            say(f"    by the bench's hand: {x}")

    if any(r.get("first_year") for r in g["runs"]):
        say("\nFIRST YEARS  (days of the year, 1 = 1 Granite; season by season: tools/type_played.py)")
        for r in g["runs"]:
            if r.get("first_year"):
                say(f"  {r['first_year']['type'] or 'type not told'} ({r['id']})")
                for x in RY.words(r["first_year"], long):
                    say(f"      {x}")

    if g["timeline"]:
        say("\nTIMELINE")
        some((f"  {p['began'][11:16]}-{p['ended'][11:16] if p['ended'] else '?    '} {p['name']}{' (second go)' if p['go'] == 2 else ''}{' ALONE' if p['alone'] else ''}: "
              f"{p['verdict'] or 'NO VERDICT'}" + (": " + cut(q, 130) if (q := "; ".join(x for x in p["notes"] if re.search(r"day [\d.]+: (alarm|gates_shut|sealed|all_inside|reopened|death|resolved|another)", x))) else "")
              for p in g["timeline"]), 24)

    say(f"\nTHE FORT'S DEAD: {len(g['deaths'])}")
    for d in g["deaths"]:
        at = "x{} y{} z{}".format(*d["at"]) if d["at"] and None not in d["at"] else "place not told"
        say(f"  {d['name']}: {d['cause']}" + (f" by {d['killer']}" if d.get("killer") else "") + f", {at}, {d['date']}; {d['scene']}"
            + (f"; {d['mood']}" if d.get("mood") else "") + (f"; from {d['from']}" if d.get("from") else "")
            + ("; told just before a save was loaded back: this death may not have happened" if d.get("undone") else ""))

    a = g["actions"]
    say(f"\nREFUSED: {a['asked']} asks, {a['done']} done, {a['refused']} refused, {a['waits']} told to wait")
    some((f"  {r['action']}" + (f" ({r['rule']})" if r["rule"] != r["action"] else "") + f": {r['refused']} of {r['asked']} refused" + (f", {r['waits']} waits" if r["waits"] else "")
          + (f", {r['in_a_row']} in a row" if r["in_a_row"] > 1 else "") + ": " + cut("; ".join(f"{w}" + (f" ({n}x)" if n > 1 else "") for w, n in r["why"][:2]), 190)
          for r in g["refusals"] if r["refused"] or r["waits"] > 2), 12)

    same = sorted(((q, r) for r in g["runs"] for q in r["same"] if q["action"] not in BY_DESIGN), key=lambda x: (-bool(x[0]["to"]), -x[0]["n"]))
    if same:
        say("\nDONE OVER AND OVER (the very same order, taken each time)")
        some((f"  {q['action']} {cut(q['target'], 90)}: {q['n']}x" + (f" to {q['to']}" if q["to"] else "") + (f", {q['nothing']} with nothing to do" if q["nothing"] else "")
              + f"; {r['what'] or r['id']}" for q, r in same), 8)

    if any(r["needs_you"] for r in g["runs"]):
        say("\nNEEDS YOU, said to a player who isn't there")
        some((f"  {n}x {x}" for r in g["runs"] for x, n in r["needs_you"]), 6)

    say("\nPROMISES (effects.jsonl): " + (", ".join(f"{k} {v}" for k, v in sorted(g["promises"].items(), key=lambda x: -x[1])) or "none read"))
    some((f"  {b['action']}: \"{b['what']}\": never {b['never']}, undone {b['undone']} ({b['class']}; by {', '.join(b['rules'][:3])})" for b in g["broken_promises"]), 10)

    say("\nERRORS")
    for r in g["runs"]:
        bits = [f"{v}x {k}" for q in ("tracebacks", "failed") for k, v in r[q].items()] + [f"Lua, {v}x {k}" for k, v in r["lua_errors"].items()] \
            + [f"bridge, {v}x {k}" for k, v in r["bridge_errors"].items()]
        if bits or r["no_answer"]:
            say(f"  {r['id']} ({r['what'] or '?'}): " + "; ".join([*bits, *([f"\"did not answer in 10 s\" {len(r['no_answer'])}x ({', '.join(sorted({c for _t, c in r['no_answer']}))})"] if r["no_answer"] else [])]))
    say(f"  tracebacks {sum(sum(r['tracebacks'].values()) for r in g['runs'])}, Lua errors {sum(sum(r['lua_errors'].values()) for r in g['runs'])}, "
        f"\"did not answer in 10 s\" {sum(len(r['no_answer']) for r in g['runs'])}, overseer started {sum(r['starts'] for r in g['runs'])}x in {len(g['runs'])} run(s)")

    q = g["speed"]
    say(f"\nSPEED: {q['s_a_year'] if q['s_a_year'] is not None else '?'} AI seconds a game year over {q['days']} days")
    for r in q["runs"]:
        if r["days"]:
            say(f"  {r['s_a_year']} s: {r['what'] or r['run']}, {r['days']} days; waiting {r['wait_ms_a_day']} ms a day"
                + (f", saves {r['save_ms_a_day']}" if r["save_ms_a_day"] else "") + (f", Lua {r['lua_mb_most']:.0f} MB at most" if r["lua_mb_most"] else ""))
            if y := r["yard_ms"]:
                say(f"    the overseer's yardstick (yard_ms, the PC's own pace): {y['middle']} ms in the middle, {y['least']} to {y['most']}, {y['rows']} rows")
            if said := process_words(r["process"]):
                say(f"    {said}")
            if said := pace_words(r["pace"]):
                say(f"    {said}")
    if q["sections"]:
        say("  sections, ms a day (of each day's six dearest) and most in a day: " + ", ".join(f"{s['section']} {s['ms_a_day']} ({s['most']:.0f})" for s in q["sections"][:8]))
    if q["slow_calls"]:
        say("  longest calls: " + ", ".join(f"{c['call']} {c['most'] / 1000:.1f} s" for c in q["slow_calls"][:6]))

    shown = [r for r in g["unseen"] if r["shown"]]
    say(f"\nROWS OF docs/unseen.md SHOWN: {len(shown)} (by the names a row gives; whether it was GOOD is for a reader)")
    some((f"  {r['row']}: {cut('; '.join(r['by']), 130)}" for r in shown), 16)
    rest = [r for r in g["unseen"] if not r["shown"]]
    if rest:
        say("  Touched, not shown:")
        some((f"  {r['row']}: {r['note']}" + (f" ({cut('; '.join(r['by']), 90)})" if r["by"] else "") for r in rest), 8)

    say("\nMISSING" + ("" if g["missing"] else ": nothing"))
    some((f"  {x}" for x in g["missing"]), 16)
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="the results folder (or run folders alone)")
    ap.add_argument("runs", nargs="*", help="run folders, or folders that hold them")
    ap.add_argument("--out", help="where game-read.txt and game-read.json go")
    ap.add_argument("--long", action="store_true", help="nothing cut from the page")
    a = ap.parse_args(argv)
    g = read(a.folder, a.runs)
    words = page(g, a.long)
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(words.encode(enc, "replace").decode(enc, "replace"))                # (a Windows console may not know a dwarf's letters)
    to = a.out or g["folder"]
    if to:
        try:
            Path(to).mkdir(parents=True, exist_ok=True)
            (Path(to) / "game-read.txt").write_text(words, encoding="utf-8")
            (Path(to) / "game-read.json").write_text(json.dumps(g, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
            print(f"Written to {Path(to) / 'game-read.txt'} and .json")
        except OSError as e:
            print(f"Not written to {to}: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
