"""The suggestion inbox, writer (a): a free detector (no tokens, no network,
read-only on the forts' logs) that writes suggestions for the project's chat
about what to improve or add to the local AI (30 Nov 2026).

    python brain/suggest_inbox.py scan --fort A=<logs/forts/site> ... [--fort-root B=<DF-AI folder>] ...
                                       [--keeper-log A=<unattended.log>] --inbox <dir>
                                       [--hours 24] [--since 2026-11-29T21:00]
    python brain/suggest_inbox.py mark <key|id> built|rejected|open --why "..." --inbox <dir>
    python brain/suggest_inbox.py list --inbox <dir> [--state open]

`--fort-root X=<DF-AI folder>` takes the newest logs/forts/* folder there and
logs/unattended.log beside it (an explicit --keeper-log X=... wins). Run hourly
by the PC's test runner beside its hourly status, and by hand.

The detectors (thresholds are the module constants below):
  repeat_no_effect  one rule's same action, same stable arguments (ids kept, job
                    ids/ticks/free text dropped), ok REPEAT_MIN+ times in a real
                    hour (C: artifact_display's display_artifact, ~44 an hour)
  flip              one rule's choice (a position or a state) for one subject
                    (squad_id, building/project ids, else the rule) changing
                    FLIP_CHANGES+ times inside FLIP_WINDOW_MIN, or A->B->A with
                    B held under FLIP_QUICK_MIN (C: beast_hunt's squad_station
                    for squad 182; well_shaft closed then opened in 42 s)
  same_warning      the same warning phrase in a rule's reason (numbers and
                    bracketed lists taken out) WARN_MIN+ cycles running, over
                    WARN_SPAN_MIN+ (C: seal_cavern "STILL OPEN: ...")
  refusal_streak    a rule refused with the same error (numbers out) REFUSE_MIN+ times
  quiet             planner_quiet's "quiet rule:" lines (run_digest.quiet_lines)
  deaths            citizen deaths by experiment.death_class: a class with
                    DEATHS_MIN+ in the window, or rising on the window before
                    (and DEATHS_RISE_MIN+), naming the top killers

An entry's key is the detector + the rule + the subject with every number
taken out, so one problem in two forts is one entry listing both. The store
is <inbox>/suggestions.json; <inbox>/Suggestions.md is rendered from it.
A scan merges: only occurrences after the last one counted (per fort) add to
the count; a rejected key stays shut until REOPEN_FACTOR x its threshold more
come ("came back after rejection"); a built key with its threshold of
occurrences after the build time reopens ("recurs after build"). Nothing is
written outside the inbox folder; writes are atomic (temp file + replace),
UTF-8, LF.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment as X  # noqa: E402
import run_digest as RD  # noqa: E402

REPEAT_MIN = 6            # the same ok action this often in a real hour
REPEAT_WINDOW_MIN = 60
FLIP_CHANGES = 3          # choice changes for one subject inside FLIP_WINDOW_MIN
FLIP_WINDOW_MIN = 15
FLIP_QUICK_MIN = 5        # A -> B -> A with B held under this long: a flip on its own
WARN_MIN = 8              # cycles with the same warning phrase, running
WARN_SPAN_MIN = 60        # ... over at least this much real time
WARN_GAP_MIN = 30         # a longer silence ends the run
REFUSE_MIN = 5
QUIET_MIN = 1             # quiet lines (one counted per real hour per target)
DEATHS_MIN = 3
DEATHS_RISE_MIN = 2
REOPEN_FACTOR = 3
EVIDENCE = 5
HISTORY = 20
DEFAULT_HOURS = 24

THRESHOLD = {"repeat_no_effect": REPEAT_MIN, "flip": FLIP_CHANGES, "same_warning": WARN_MIN,
             "refusal_streak": REFUSE_MIN, "quiet": QUIET_MIN, "deaths": DEATHS_MIN}

LOOK = {
    "repeat_no_effect": "an ok action with no effect: check the effect in a later report and back off via "
                        "the attempt ledger (planner_backoff / Memory.repeat_book)",
    "flip": "a choice that keeps changing back: give the choice a hysteresis or a hold time (keep the "
            "last pick unless the new one is clearly better, or for N minutes)",
    "same_warning": "the rule keeps saying the same thing and nothing changes: either act on it (a new "
                    "step or a Needs-you line) or stop saying it each cycle",
    "refusal_streak": "the same refusal again and again: fix the cause in the bridge, or check the "
                      "precondition before proposing and back off (planner_refusal_streak)",
    "quiet": "a target unmet while its rule stays quiet: find why the owning rule doesn't act "
             "(a guard, a cooldown, a missing report field)",
    "deaths": "citizens dying of one class: read the killers' lines and the rules that should have "
              "prevented it (shelter, seal, drink, calm)",
}

# action keys that are not the action's identity: job ids, times, free text
VOLATILE = {"job_id", "job_ids", "job", "tick", "ticks", "time", "at", "seq", "cycle", "nonce", "stamp",
            "why", "reason", "what", "note", "notes", "text", "words", "label"}
# the keys a choice is made of (a position or a state)
CHOICE_KEYS = ("x", "y", "z", "pos", "close", "closed", "open", "opened", "shut", "state", "on", "off",
               "enabled", "active", "mode", "lock", "locked", "stage", "step")
WARN_WORDS = re.compile(r"\b(still|can't|cannot|can not|won't|unable|missing|stuck|nothing|failed|"
                        r"no way|not yet|warning|blocked|short of|out of)\b", re.I)
_CAPS = re.compile(r"\b[A-Z]{3,}(?:\s+[A-Z]{2,})*\b")
_DIGITS = re.compile(r"\d+(\.\d+)?")
_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


def _norm(text, n=160) -> str:
    """Numbers out (x119 -> x#), spaces squeezed."""
    return re.sub(r"\s+", " ", _DIGITS.sub("#", str(text or ""))).strip()[:n]


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def _sig_params(action: dict) -> dict:
    out = {}
    for k, v in sorted(action.items()):
        if k == "type" or k in VOLATILE:
            continue
        if isinstance(v, str) and len(v) > 40:
            continue
        out[k] = v
    return out


def _evidence(t, fort, d) -> str:
    act = d.get("action")
    act = json.dumps(act, sort_keys=True, ensure_ascii=False)[:160] if act is not None else ""
    reason = str(d.get("reason") or "").replace("\n", " ")[:200]
    r = d.get("result")
    if _refused(r):
        act += " -> refused: " + str(r.get("error") or r.get("refused") or r.get("rejected") or "")[:100]
    return f"{t.strftime('%Y-%m-%d %H:%M:%S')} | {fort} | {reason} | {act}"


def _ok(r) -> bool:
    return r is True or (isinstance(r, dict) and r.get("ok") is True)


def _refused(r) -> bool:
    return isinstance(r, dict) and (r.get("ok") is False or bool(r.get("rejected")))


def _hit(detector, rule, subject, title, times, evidence, fort, extra=None):
    key = f"{detector}|{rule}|{_norm(subject)}"
    return {"key": key, "detector": detector, "rule": rule, "title": title, "fort": fort,
            "times": sorted(times), "evidence": evidence[-EVIDENCE:], "extra": extra or {}}


def _max_in_window(times, minutes) -> tuple[int, int]:
    """(the most times inside any window of `minutes`, the index it ends at)."""
    best, end, lo = 0, -1, 0
    span = timedelta(minutes=minutes)
    for hi, t in enumerate(times):
        while t - times[lo] > span:
            lo += 1
        if hi - lo + 1 > best:
            best, end = hi - lo + 1, hi
    return best, end


# --------------------------------------------------------------------------- the detectors

def detect_fort(fort: str, rows: list, keeper_lines: list | None = None) -> list:
    """Every hit for one fort's rows [(time, row)] (and its keeper log's quiet lines)."""
    hits = []
    repeat = defaultdict(list)        # (rule, type, sig) -> [(t, row)]
    choices = defaultdict(list)       # (rule, type, subject) -> [(t, choice, row)]
    warns = defaultdict(list)         # (rule, phrase) -> [(t, row)]
    refusals = defaultdict(list)      # (rule, error) -> [(t, row)]
    for t, d in rows:
        if d.get("kind") != "decision":
            continue
        rule = str(d.get("rule") or "?")
        act = d.get("action") if isinstance(d.get("action"), dict) else {}
        typ = str(act.get("type") or "?")
        r = d.get("result")
        if _refused(r):
            err = _norm(r.get("error") or r.get("refused") or r.get("rejected") or "refused", 140)
            refusals[(rule, err)].append((t, d))
        else:
            params = _sig_params(act)
            if _ok(r):
                repeat[(rule, typ, json.dumps(params, sort_keys=True, ensure_ascii=False))].append((t, d))
            ids = {k: v for k, v in params.items() if k == "id" or k.endswith("_id")}
            ch = {k: params[k] for k in CHOICE_KEYS if k in params}
            if not ch and isinstance(r, dict):
                ch = {k: r[k] for k in ("state", "stage") if isinstance(r.get(k), (str, bool, int))}
            if ch:
                choices[(rule, typ, json.dumps(ids, sort_keys=True))].append(
                    (t, json.dumps(ch, sort_keys=True), d))
        reason = str(d.get("reason") or "")
        for phrase in _warn_phrases(reason):
            warns[(rule, phrase)].append((t, d))

    for (rule, typ, sig), xs in repeat.items():
        times = [t for t, _ in xs]
        top, end = _max_in_window(times, REPEAT_WINDOW_MIN)
        if top >= REPEAT_MIN:
            names = ",".join(sorted(json.loads(sig)))
            hits.append(_hit("repeat_no_effect", rule, f"{typ}[{names}]",
                             f"{rule}: the same {typ} {sig if len(sig) < 80 else ''} done ok {top}x in a real hour",
                             times, [_evidence(t, fort, d) for t, d in xs[max(0, end - EVIDENCE + 1):end + 1]],
                             fort, {"max_per_hour": top}))

    for (rule, typ, ids), xs in choices.items():
        changes = []                      # index of each row whose choice differs from the one before
        for i in range(1, len(xs)):
            if xs[i][1] != xs[i - 1][1]:
                changes.append(i)
        if not changes:
            continue
        ctimes = [xs[i][0] for i in changes]
        top, end = _max_in_window(ctimes, FLIP_WINDOW_MIN)
        quick = []
        for a, b in zip(changes, changes[1:]):
            if xs[b][1] == xs[a - 1][1] and xs[b][0] - xs[a][0] < timedelta(minutes=FLIP_QUICK_MIN):
                quick.append((a, b))
        if top < FLIP_CHANGES and not quick:
            continue
        names = ",".join(sorted(json.loads(ids))) or "-"
        vals = sorted({c for _, c, _ in xs}, key=lambda c: -sum(1 for _, x, _ in xs if x == c))[:2]
        if top >= FLIP_CHANGES:
            sel = changes[max(0, end - EVIDENCE + 1):end + 1]
            how = f"changed {top}x in {FLIP_WINDOW_MIN} min"
        else:
            a, b = quick[-1]
            sel = [a - 1, a, b]
            how = f"changed and changed back in {int((xs[b][0] - xs[a][0]).total_seconds())} s"
        hits.append(_hit("flip", rule, f"{typ}[{names}]",
                         f"{rule}: {typ} {ids if ids != '{}' else ''} {how} ({' / '.join(vals)})",
                         ctimes, [_evidence(xs[i][0], fort, xs[i][2]) for i in sel], fort,
                         {"changes": top}))

    for (rule, phrase), xs in warns.items():
        run, best = [], []
        for t, d in xs:
            if run and t - run[-1][0] > timedelta(minutes=WARN_GAP_MIN):
                run = []
            run.append((t, d))
            if len(run) >= WARN_MIN and run[-1][0] - run[0][0] >= timedelta(minutes=WARN_SPAN_MIN) \
                    and len(run) >= len(best):
                best = list(run)
        if best:
            mins = int((best[-1][0] - best[0][0]).total_seconds() // 60)
            hits.append(_hit("same_warning", rule, phrase,
                             f"{rule} says \"{phrase[:90]}\" {len(best)} cycles running over {mins} min",
                             [t for t, _ in best], [_evidence(t, fort, d) for t, d in best[-EVIDENCE:]], fort))

    for (rule, err), xs in refusals.items():
        if len(xs) >= REFUSE_MIN:
            hits.append(_hit("refusal_streak", rule, err, f"{rule} refused {len(xs)}x: {err[:100]}",
                             [t for t, _ in xs], [_evidence(t, fort, d) for t, d in xs[-EVIDENCE:]], fort))

    per_hour = {}
    for t, line in keeper_lines or []:
        target = _norm(line.split(",")[0], 120)
        m = re.search(r"and (.+?) (?:has|have) not acted", line)
        rule = m.group(1).replace(" ", "") if m else "?"
        per_hour.setdefault((rule, target), {})[t.strftime("%Y-%m-%d %H")] = (t, line)
    for (rule, target), hours in per_hour.items():
        xs = sorted(hours.values())
        if len(xs) >= QUIET_MIN:
            hits.append(_hit("quiet", rule, target, f"{target[:110]} ({rule} quiet)", [t for t, _ in xs],
                             [f"{t.strftime('%Y-%m-%d %H:%M:%S')} | {fort} | {ln[:200]} | " for t, ln in xs[-EVIDENCE:]],
                             fort))
    return hits


def _warn_phrases(reason: str) -> list:
    """The warning parts of a reason, numbers and bracketed lists out."""
    out = []
    for part in re.split(r"(?<=[.;!])\s+|\s+-\s+|;\s*", reason):
        if not part.strip():
            continue
        if _CAPS.search(part) or WARN_WORDS.search(part):
            p = _norm(_BRACKETS.sub("", part), 120).rstrip(" .;:,")
            if len(p) >= 8 and p not in out:
                out.append(p)
    return out


def deaths_of(fort: str, rows: list) -> list:
    """[(time, class, killer, evidence)] for each citizen's death, each unit once."""
    out, seen = [], set()
    for t, d in rows:
        if d.get("kind") != "event":
            continue
        ev = d.get("event") or {}
        if not X._citizen_death(ev):
            continue
        uid = ev.get("unit_id")
        if uid is not None and uid in seen:
            continue
        seen.add(uid)
        killer = str(ev.get("killer") or ev.get("cause") or "?")[:60]
        out.append((t, X.death_class(ev), killer,
                    f"{t.strftime('%Y-%m-%d %H:%M:%S')} | {fort} | {str(ev.get('name') or '?')[:60]} died: "
                    f"{killer} | {ev.get('cause') or ''}"))
    return out


def detect_deaths(cur: dict, prev: dict) -> list:
    """cur/prev: {fort: deaths_of(...)} for this window and the one before."""
    hits = []
    for c in X.DEATH_CLASSES:
        now = [(f, x) for f, xs in cur.items() for x in xs if x[1] == c]
        before = sum(1 for xs in prev.values() for x in xs if x[1] == c)
        n = len(now)
        if not (n >= DEATHS_MIN or (n > before and n >= DEATHS_RISE_MIN)):
            continue
        top = Counter(x[2] for _, x in now).most_common(3)
        kill = ", ".join(f"{k} x{v}" for k, v in top)
        for fort in sorted({f for f, _ in now}):
            mine = [x for f, x in now if f == fort]
            hits.append(_hit("deaths", c, c, f"{n} citizen deaths by {c.replace('_', ' ')} "
                             f"({before} the window before); top killers: {kill}",
                             [x[0] for x in mine], [x[3] for x in mine[-EVIDENCE:]], fort,
                             {"window": n, "before": before}))
    return hits


# --------------------------------------------------------------------------- the store

def load(inbox) -> dict:
    p = Path(inbox) / "suggestions.json"
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(s, dict) and isinstance(s.get("entries"), dict):
            return s
    except (OSError, ValueError):
        pass
    return {"version": 1, "entries": {}}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def save(inbox, store: dict) -> None:
    inbox = Path(inbox)
    _write(inbox / "suggestions.json", json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    _write(inbox / "Suggestions.md", render(store))


def short_id(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def _note(e: dict, now: datetime, what: str) -> None:
    e.setdefault("history", []).append({"time": _iso(now), "what": what})
    e["history"] = e["history"][-HISTORY:]


def merge(store: dict, hits: list, now: datetime) -> dict:
    """The hits into the store (see the module's words). Returns {new, updated, reopened}."""
    stats = Counter()
    by_key = defaultdict(list)
    for h in hits:
        by_key[h["key"]].append(h)
    for key, hs in by_key.items():
        e = store["entries"].get(key)
        fresh = e is None
        if fresh:
            e = {"key": key, "id": short_id(key), "detector": hs[0]["detector"], "rule": hs[0]["rule"],
                 "forts": [], "count": 0, "first_seen": None, "last_seen": None, "evidence": [],
                 "look": LOOK.get(hs[0]["detector"], ""), "state": "open", "why": "", "history": [],
                 "seen_upto": {}, "since_state": 0, "state_time": _iso(now)}
            _note(e, now, "found")
        upto = e.setdefault("seen_upto", {})
        added = after_state = 0
        st_time = X._time(e.get("state_time"))
        for h in hs:
            f = h["fort"]
            last = X._time(upto.get(f))
            new = [t for t in h["times"] if last is None or t > last]
            added += len(new)
            if st_time is not None:
                after_state += sum(1 for t in new if t > st_time)
            if h["times"]:
                upto[f] = _iso(max(h["times"]))
                if e["first_seen"] is None or h["times"][0] < X._time(e["first_seen"]):
                    e["first_seen"] = _iso(h["times"][0])
                if e["last_seen"] is None or h["times"][-1] > X._time(e["last_seen"]):
                    e["last_seen"] = _iso(h["times"][-1])
            if f not in e["forts"]:
                e["forts"] = sorted(e["forts"] + [f])
        if not added and not fresh:
            continue
        e["count"] += added
        e["since_state"] = int(e.get("since_state") or 0) + after_state
        e["title"] = max(hs, key=lambda h: len(h["times"]))["title"]
        e["extra"] = {h["fort"]: h["extra"] for h in hs if h["extra"]} or e.get("extra", {})
        ev = list(e.get("evidence") or [])
        for h in hs:
            ev += [x for x in h["evidence"] if x not in ev]
        e["evidence"] = sorted(ev)[-EVIDENCE:]
        thr = THRESHOLD.get(e["detector"], 1)
        if e["state"] == "rejected" and e["since_state"] >= REOPEN_FACTOR * thr:
            _reopen(e, now, f"came back after rejection ({e['since_state']} more since)")
            stats["reopened"] += 1
        elif e["state"] == "built" and e["since_state"] >= thr:
            _reopen(e, now, f"recurs after build ({e['since_state']} since)")
            stats["reopened"] += 1
        store["entries"][key] = e
        stats["new" if fresh else "updated"] += 1
    store["scanned"] = _iso(now)
    return dict(stats)


def _reopen(e, now, what):
    e["state"], e["state_time"], e["since_state"] = "open", _iso(now), 0
    e["why"] = what
    _note(e, now, what)


def find(store: dict, key: str) -> dict | None:
    es = store["entries"]
    if key in es:
        return es[key]
    m = [e for e in es.values() if e.get("id") == key] or [e for k, e in es.items() if k.startswith(key)]
    return m[0] if len(m) == 1 else None


def mark(store: dict, key: str, state: str, why: str, now: datetime) -> dict:
    e = find(store, key)
    if e is None:
        raise KeyError(key)
    e["state"], e["why"], e["state_time"], e["since_state"] = state, why, _iso(now), 0
    _note(e, now, f"marked {state}: {why}" if why else f"marked {state}")
    return e


def _sorted_open(store):
    es = [e for e in store["entries"].values() if e.get("state") == "open"]
    es.sort(key=lambda e: e.get("last_seen") or "", reverse=True)
    es.sort(key=lambda e: -int(e.get("count") or 0))
    return es


def render(store: dict) -> str:
    out = ["# Suggestions for the local AI", "",
           f"Written by brain/suggest_inbox.py (no tokens) at {store.get('scanned') or '?'}. "
           "Mark one: `python brain/suggest_inbox.py mark <id> built|rejected|open --why \"...\" --inbox <dir>`.", ""]
    op = _sorted_open(store)
    out += [f"## Open ({len(op)})", ""]
    if not op:
        out += ["- none", ""]
    for e in op:
        out += [f"### [{e['id']}] {e.get('title') or e['key']}", "",
                f"- detector: {e['detector']}; rule: {e['rule']}; forts: {', '.join(e['forts'])}; "
                f"count: {e['count']}; first {e['first_seen']}, last {e['last_seen']}",
                f"- key: `{e['key']}`"]
        if e.get("why"):
            out.append(f"- note: {e['why']}")
        out.append(f"- suggested look: {e.get('look', '')}")
        out += ["- evidence:"] + [f"    - {x}" for x in e.get("evidence") or []] + [""]
    done = [e for e in store["entries"].values() if e.get("state") in ("built", "rejected")]
    done.sort(key=lambda e: e.get("state_time") or "", reverse=True)
    out += [f"## Built or rejected ({len(done)})", ""]
    out += [f"- [{e['id']}] {e['state']} {(e.get('state_time') or '')[:16]}: {(e.get('title') or e['key'])[:120]}"
            f"{' -- ' + e['why'] if e.get('why') else ''}" for e in done] or ["- none"]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- the scan

def newest_fort(root) -> Path | None:
    """The newest logs/forts/* folder under a DF-AI folder."""
    base = Path(root) / "logs" / "forts"
    try:
        ds = [d for d in base.iterdir() if d.is_dir()]
    except OSError:
        return None

    def age(d):
        j = d / "journal.jsonl"
        try:
            return (j if j.exists() else d).stat().st_mtime
        except OSError:
            return 0.0
    return max(ds, key=age) if ds else None


def scan(forts: dict, keeper: dict, since: datetime, until: datetime) -> list:
    """forts {letter: folder}, keeper {letter: log}: every hit in [since, until]."""
    hits, cur, prev = [], {}, {}
    span = until - since
    for name, folder in sorted(forts.items()):
        if folder is None:
            continue
        all_rows = sorted(RD.rows(folder, since - span, until), key=lambda x: x[0])
        cut = bisect_left([t for t, _ in all_rows], since)
        now_rows, old_rows = all_rows[cut:], all_rows[:cut]
        hits += detect_fort(name, now_rows, RD.quiet_lines(keeper.get(name), since, until))
        cur[name], prev[name] = deaths_of(name, now_rows), deaths_of(name, old_rows)
    return hits + detect_deaths(cur, prev)


def _pairs(xs) -> dict:
    out = {}
    for x in xs or []:
        k, sep, v = x.partition("=")
        if not sep or not k or not v:
            raise SystemExit(f"want NAME=path, got {x!r}")
        out[k] = v
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("scan")
    sc.add_argument("--fort", action="append", default=[])
    sc.add_argument("--fort-root", action="append", default=[])
    sc.add_argument("--keeper-log", action="append", default=[])
    sc.add_argument("--inbox", required=True)
    sc.add_argument("--hours", type=float)
    sc.add_argument("--since")
    mk = sub.add_parser("mark")
    mk.add_argument("key")
    mk.add_argument("state", choices=("built", "rejected", "open"))
    mk.add_argument("--why", default="")
    mk.add_argument("--inbox", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--inbox", required=True)
    ls.add_argument("--state", choices=("open", "built", "rejected"))
    a = ap.parse_args(argv)
    now = datetime.now().replace(microsecond=0)
    store = load(a.inbox)
    if a.cmd == "scan":
        forts = {k: Path(v) for k, v in _pairs(a.fort).items()}
        keeper = {k: Path(v) for k, v in _pairs(a.keeper_log).items()}
        for k, v in _pairs(a.fort_root).items():
            forts[k] = newest_fort(v)
            keeper.setdefault(k, Path(v) / "logs" / "unattended.log")
            if forts[k] is None:
                print(f"{k}: no logs/forts/* under {v}", file=sys.stderr)
        hours = a.hours if a.hours is not None else DEFAULT_HOURS
        if a.since:
            since = datetime.fromisoformat(a.since)
            until = since + timedelta(hours=a.hours) if a.hours is not None else now
        else:
            since, until = now - timedelta(hours=hours), now
        hits = scan(forts, keeper, since, until)
        st = merge(store, hits, now)
        save(a.inbox, store)
        op = sum(1 for e in store["entries"].values() if e.get("state") == "open")
        print(f"suggest_inbox: {len(hits)} hit(s) from {len(forts)} fort(s), {since:%Y-%m-%d %H:%M} to "
              f"{until:%Y-%m-%d %H:%M}; new {st.get('new', 0)}, updated {st.get('updated', 0)}, "
              f"reopened {st.get('reopened', 0)}; {op} open -> {Path(a.inbox) / 'Suggestions.md'}")
        return 0
    if a.cmd == "mark":
        try:
            e = mark(store, a.key, a.state, a.why, now)
        except KeyError:
            print(f"no single suggestion matches {a.key!r}", file=sys.stderr)
            return 1
        save(a.inbox, store)
        print(f"[{e['id']}] {e['state']}: {e.get('title') or e['key']}")
        return 0
    es = _sorted_open(store) if a.state == "open" else sorted(
        (e for e in store["entries"].values() if a.state is None or e.get("state") == a.state),
        key=lambda e: (e.get("state") != "open", -int(e.get("count") or 0)))
    for e in es:
        print(f"[{e['id']}] {e['state']:8} x{e['count']:<5} {','.join(e['forts']):6} {e.get('title') or e['key']}")
    if not es:
        print("no suggestions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
