"""The suggestion inbox, writer (a): a free detector (no tokens, no network,
read-only on the forts' logs) that writes suggestions for the project's chat
about what to improve or add to the local AI (30 Nov 2026).

    python brain/suggest_inbox.py scan --fort A=<logs/forts/site> ... [--fort-root B=<DF-AI folder>] ...
                                       [--keeper-log A=<unattended.log>] --inbox <dir>
                                       [--hours 24] [--since 2026-11-29T21:00]
    python brain/suggest_inbox.py mark <key|id> built|rejected|open|stale --why "..." [--in 0.109.2] --inbox <dir>
    python brain/suggest_inbox.py marks <file.json> --inbox <dir>       [{"id", "state", "why", "in"}, ...] at once
    python brain/suggest_inbox.py list --inbox <dir> [--state open]
    python brain/suggest_inbox.py top --inbox <dir> [-n 5]              what recurs on the newest version run

`--fort-root X=<DF-AI folder>` takes the newest logs/forts/* folder there and
logs/unattended.log beside it (an explicit --keeper-log X=... wins). Run hourly
by the PC's test runner beside its hourly status, and by hand.

The detectors (thresholds are the module constants below):
  repeat_no_effect  one rule's same action, same stable arguments (ids kept, job
                    ids/ticks/free text dropped), ok REPEAT_MIN+ times in a real
                    hour AND its result carrying a new id each time (job_id,
                    order_id, ...: it made something new and asks again; C:
                    artifact_display's display_artifact, ~44 an hour)
  never_settles     the same for any other ok action, at SETTLE_MIN+ in
                    SETTLE_WINDOW_MIN (every cycle for hours), ranked last:
                    the routine sweeps (survey_water, census...) stay under it
  flip              one rule's choice (a position or an on/off state in the
                    action, else the result's per-item stage, e.g. well_shaft's
                    wells[{project_id, stage, was}]) for one subject changing
                    FLIP_CHANGES+ times inside FLIP_WINDOW_MIN (and FLIP_GAME_DAYS), or reversed
                    within FLIP_QUICK_MIN (and FLIP_QUICK_DAYS; C: beast_hunt's squad_station for
                    squad 182; well_shaft closed then opened in 42 s; civ_alert)
  same_warning      the same warning phrase in a rule's reason (numbers,
                    bracketed asides and quoted DF names taken out) WARN_MIN+
                    cycles running, over WARN_SPAN_MIN+ (C: seal_cavern "STILL
                    OPEN: ..."); left out when said mostly on refused rows of a
                    rule with a refusal_streak
  refusal_streak    a rule refused with the same error (numbers out) REFUSE_MIN+ times and
                    REFUSE_RATE+ inside one real hour (a backed-off rule stays out);
                    "waiting"/"searching" answers go to stalled_wait instead, and
                    "nothing_to_do" answers are a done state, not counted
  stalled_wait      the same waiting answer, numbers kept, STALL_ROWS+ times over STALL_MIN+ min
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
occurrences after the build time reopens ("recurs after build"; marked with
--in <version>, only those on that version or a newer one count). Each
occurrence is tagged with the bridge version connected at its time (the
keeper log's "Connected: bridge X" lines, unattended.old*.log beside it
included; "?" before the first one): an entry keeps a count per version and
its last_version, so a finding seen only on old code reads as such.

(0.109.2) Stale: every scan adds up the game time each fort has run on each
version (store["watched"], from the journals' dates). An open entry whose forts
ran STALE_YEARS fort-years together on versions newer than its last_version
without the pattern (or, its forts no longer run, all forts STALE_YEARS_ANY) is
closed by itself: state "stale", kept with all its history, open again at the
first occurrence after that. A pattern of deaths needs STALE_DEATHS times as
long. The open list, `top` and store["top"] go by what recurs on the newest
version run, then the one before it, not by the all-time count. Nothing is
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
try:
    from expected_bridge import EXPECTED_BRIDGE_VERSION as CURRENT  # noqa: E402
except ImportError:                     # pragma: no cover
    CURRENT = ""

REPEAT_MIN = 6            # the same ok action making a NEW thing (a fresh job/order id) this often in a real hour
REPEAT_WINDOW_MIN = 60
REPEAT_GAME_DAYS = 84     # (0.117) ... and inside a season: a quick game runs a year in that hour
FRESH_SHARE = 0.8         # ... "fresh": a result id the action doesn't carry, this share of the rows distinct
SETTLE_MIN = 120          # any other same ok action this often ...
SETTLE_WINDOW_MIN = 180   # ... inside this window (every cycle for hours): never_settles, ranked last
FLIP_CHANGES = 3          # choice changes for one subject inside FLIP_WINDOW_MIN
FLIP_WINDOW_MIN = 15
FLIP_GAME_DAYS = 28       # ... and inside so many game days (a quick game runs a season in a quarter of an hour)
FLIP_QUICK_MIN = 5        # A -> B -> A with B held under this long: a flip on its own
FLIP_QUICK_DAYS = 3       # ... and this many game days
WARN_MIN = 8              # cycles with the same warning phrase, running
WARN_SPAN_MIN = 60        # ... over at least this much real time
WARN_GAP_MIN = 30         # a longer silence ends the run
WARN_KEY_LEN = 90         # a phrase's first chars: a list of counts after it doesn't split the entry
REFUSE_MIN = 5
REFUSE_RATE = 3           # ... and at least this many inside one real hour (a backed-off rule stays under it)
REFUSE_GAME_DAYS = 10     # (0.117) ... those REFUSE_RATE inside so many game days: a rule that rests a week is backed off
STALL_ROWS = 5            # a waiting answer (result.waiting/searching) with the SAME full message, numbers kept,
STALL_MIN = 30            # ... this many rows over at least this many real minutes: a wait that does not move
COVER_SHARE = 0.8         # the window before counts for "rising" deaths only when the journals cover this share
EFFECT_KEYS = ("given", "joined", "widened", "assigned", "changed", "released", "placed", "made", "moved")
QUIET_MIN = 1             # quiet lines (one counted per real hour per target)
DEATHS_MIN = 3
DEATHS_RISE_MIN = 2
REOPEN_FACTOR = 3
EVIDENCE = 5
HISTORY = 20
DEFAULT_HOURS = 24
STALE_YEARS = 3           # fort-years on newer versions, in the entry's own forts, without the pattern: stale
STALE_YEARS_ANY = 10      # ... in all the forts together, for an entry whose own forts no longer run
RETIRED_DAYS = 7          # (0.118v) ... not watched for so many days while another fort was: it no longer runs
STALE_DEATHS = 2          # ... times this for a pattern of deaths (rarer)
YEAR_TICKS = 403200
WATCH_GAP_TICKS = 100800  # a jump past a season between two rows: another save, not time watched
TOP = 5

LOW_RANK = ("never_settles",)   # listed after the rest
THRESHOLD = {"repeat_no_effect": REPEAT_MIN, "never_settles": SETTLE_MIN, "flip": FLIP_CHANGES, "same_warning": WARN_MIN,
             "refusal_streak": REFUSE_MIN, "stalled_wait": STALL_ROWS, "quiet": QUIET_MIN, "deaths": DEATHS_MIN}

LOOK = {
    "repeat_no_effect": "an ok action with no effect: check the effect in a later report and back off via "
                        "the attempt ledger (planner_backoff / Memory.repeat_book)",
    "never_settles": "a sweep that runs every cycle for hours with the same arguments: fine if it is "
                     "cheap and idempotent; else give it a 'nothing changed' answer and a cooldown",
    "flip": "a choice that keeps changing back: give the choice a hysteresis or a hold time (keep the "
            "last pick unless the new one is clearly better, or for N minutes)",
    "same_warning": "the rule keeps saying the same thing and nothing changes: either act on it (a new "
                    "step or a Needs-you line) or stop saying it each cycle",
    "refusal_streak": "the same refusal again and again: fix the cause in the bridge, or check the "
                      "precondition before proposing and back off (planner_refusal_streak)",
    "stalled_wait": "a step that answers 'waiting' with the very same message for a long time: it is stuck, "
                    "not progressing (the stuck sweep should see it), or it is asked too often while it waits",
    "never_built": "a building ordered and still not standing, its blocker named: find the rule that should "
                   "supply it, or stop ordering it where it can't be had",
    "quiet": "a target unmet while its rule stays quiet: find why the owning rule doesn't act "
             "(a guard, a cooldown, a missing report field)",
    "deaths": "citizens dying of one class: read the killers' lines and the rules that should have "
              "prevented it (shelter, seal, drink, calm)",
}

# (0.117) why an on/off was ended that says its cause is over: the alarm did its work, no choice went back
CAUSE_OVER = re.compile(r"\b(?:is|are|has been|have been) gone\b|\bno tree is marked\b", re.I)
# (0.117) "kept for strange moods, which can't wait for it": what a store is for, no warning
NO_WARNING = re.compile(r",?\s*which can't wait\b[^:;]*", re.I)
# (0.117) looks and renewals asked all day by design (they answer fast and change nothing when nothing changed)
BY_DESIGN = {"survey_water", "scan_entrances", "dismiss_alerts", "census", "seal_keep", "fight_watch", "alarm_watch"}

# action keys that are not the action's identity: job ids, times, free text
VOLATILE = {"job_id", "job_ids", "job", "tick", "ticks", "time", "at", "seq", "cycle", "nonce", "stamp",
            "why", "reason", "what", "note", "notes", "text", "words", "label"}
# the keys a choice is made of (a position or a state)
CHOICE_KEYS = ("x", "y", "z", "pos", "close", "closed", "open", "opened", "shut", "state", "on", "off",
               "enabled", "active", "mode", "lock", "locked")       # not step/stage: progress, not a choice
WARN_WORDS = re.compile(r"\b(still|can't|cannot|can not|won't|unable|missing|stuck|failed|"
                        r"no way|not yet|warning|blocked|short of|out of)\b", re.I)
_CAPS = re.compile(r"\b[A-Z]{3,}(?:\s+[A-Z]{2,})*\b")
_DIGITS = re.compile(r"\d+(\.\d+)?")
_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
# a DF name with its quoted nickname (Arstruk Dakësru Gozru "Paddlecrevice the Hellish"): one beast or dwarf
_NAMED = re.compile(r'(?:[^\s,;:"()]+\s+){0,4}"[^"]{1,60}"')
WARN_REFUSED_SHARE = 0.8  # a warning said mostly on refused rows is left to that rule's refusal_streak
# a per-item stage in a result ("opened" is the same state as "open")
STAGE_SAME = {"opened": "open", "opening": "open", "shut": "closed", "close": "closed", "closing": "closed",
              "kept_shut": "closed", "held_shut": "closed", "pulling": "open"}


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


def _waiting(r) -> bool:
    return isinstance(r, dict) and bool(r.get("waiting") or r.get("searching"))


def _done_state(r) -> bool:
    return isinstance(r, dict) and bool(r.get("nothing_to_do"))


def _effect(r) -> bool:
    """A result that says it changed something (a positive count)."""
    if not isinstance(r, dict):
        return False
    for k in EFFECT_KEYS:
        v = r.get(k)
        if (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0) or (isinstance(v, list) and v):
            return True
    return False


def _reason_numbers(reason) -> tuple:
    clean = _NAMED.sub("", _BRACKETS.sub("", str(reason or "")))
    return tuple(m.group(0) for m in _DIGITS.finditer(clean))[:2]   # the leading counts (stock, target)


def _hit(detector, rule, subject, title, times, evidence, fort, extra=None):
    key = f"{detector}|{rule}|{_norm(subject)}"
    title = re.sub(r"\s+", " ", title).replace(" )", ")").strip()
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


def _most_in(xs, minutes, days) -> tuple[int, int]:
    """(0.117) _max_in_window over rows [(t, row)], the rows inside `days` game days as well (rows without a date: real time alone)."""
    best, end, lo = 0, -1, 0
    span, at = timedelta(minutes=minutes), [_game_day(d) for _, d in xs]
    for hi, (t, _) in enumerate(xs):
        while t - xs[lo][0] > span or (at[lo] is not None and at[hi] is not None and abs(at[hi] - at[lo]) > days):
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
    waits = defaultdict(list)         # (rule, full message) -> [(t, row)]
    for t, d in rows:
        if d.get("kind") != "decision":
            continue
        rule = str(d.get("rule") or "?")
        act = d.get("action") if isinstance(d.get("action"), dict) else {}
        typ = str(act.get("type") or "?")
        r = d.get("result")
        if _done_state(r):
            continue                  # "nothing to do": a done state, not a refusal
        if _refused(r) and _waiting(r):
            msg = re.sub(r"\s+", " ", _NAMED.sub("<name>", str(r.get("error") or r.get("refused")
                                                               or r.get("rejected") or "waiting"))).strip()[:200]
            waits[(rule, msg)].append((t, d))
        elif _refused(r):
            err = _norm(_NAMED.sub("<name>", str(r.get("error") or r.get("refused") or r.get("rejected")
                                                  or "refused")), 140)
            refusals[(rule, err)].append((t, d))
        else:
            params = _sig_params(act)
            if _ok(r):
                repeat[(rule, typ, json.dumps(params, sort_keys=True, ensure_ascii=False))].append((t, d))
            ids = {k: v for k, v in params.items() if k == "id" or k.endswith("_id")}
            ch = {k: params[k] for k in CHOICE_KEYS if k in params}
            if ch:
                choices[(rule, typ, json.dumps(ids, sort_keys=True))].append(
                    (t, json.dumps(ch, sort_keys=True), d, None))
            # the result's own state: per item (well_shaft's wells[{project_id, stage, was}]) or whole
            for sub, stage, was in _result_stages(r):
                choices[(rule, typ + ":stage", json.dumps(sub, sort_keys=True))].append(
                    (t, json.dumps({"stage": stage}), d, json.dumps({"stage": was}) if was else None))
        reason = str(d.get("reason") or "")
        for phrase in _warn_phrases(reason):
            warns[(rule, phrase)].append((t, d))
    hits += _repeats(fort, repeat)
    hits += _flips(fort, choices)

    for (rule, phrase), xs in warns.items():
        run, best = [], []
        for t, d in xs:
            if run and t - run[-1][0] > timedelta(minutes=WARN_GAP_MIN):
                run = []
            run.append((t, d))
            if len(run) >= WARN_MIN and run[-1][0] - run[0][0] >= timedelta(minutes=WARN_SPAN_MIN) \
                    and len(run) >= len(best):
                best = list(run)
        refused = sum(1 for _, d in best if _refused(d.get("result")))
        if best and refused >= WARN_REFUSED_SHARE * len(best) and \
                sum(len(v) for (r, _), v in refusals.items() if r == rule) >= REFUSE_MIN:
            best = []
        if best:                      # said while nothing changes: refused, done, or the same action each time
            sigs = Counter(json.dumps(_sig_params(d.get("action") if isinstance(d.get("action"), dict) else {}),
                                      sort_keys=True) for _, d in best)
            stuck = sum(1 for _, d in best if _refused(d.get("result")) or _done_state(d.get("result")))
            if stuck < 0.5 * len(best) and sigs.most_common(1)[0][1] < 0.5 * len(best):
                best = []
            nums = [_reason_numbers(d.get("reason")) for _, d in best]
            if stuck < 0.5 * len(best) and sum(1 for a, b in zip(nums, nums[1:]) if a != b) >= 0.5 * (len(best) - 1):
                best = []             # (0.117) done each time and its counts move: work, not a warning nobody hears
        if best:
            mins = int((best[-1][0] - best[0][0]).total_seconds() // 60)
            hits.append(_hit("same_warning", rule, phrase,
                             f"{rule} says \"{phrase[:90]}\" {len(best)} cycles running over {mins} min",
                             [t for t, _ in best], [_evidence(t, fort, d) for t, d in best[-EVIDENCE:]], fort))

    for (rule, err), xs in refusals.items():
        if len(xs) < REFUSE_MIN:
            continue
        times = [t for t, _ in xs]
        peak, _ = _most_in(xs, 60, REFUSE_GAME_DAYS)
        if peak < REFUSE_RATE:
            continue                  # backed off: fewer than REFUSE_RATE an hour at its worst
        gaps = sorted((b - a).total_seconds() for a, b in zip(times, times[1:]))
        med = int(gaps[len(gaps) // 2] // 60) if gaps else 0
        hits.append(_hit("refusal_streak", rule, err,
                         f"{rule} refused {len(xs)}x (peak {peak} an hour, median gap {med} min): {err[:100]}",
                         times, [_evidence(t, fort, d) for t, d in xs[-EVIDENCE:]], fort,
                         {"peak_per_hour": peak, "median_gap_min": med}))

    for (rule, msg), xs in waits.items():
        run, best = [], []
        for t, d in xs:
            if run and t - run[-1][0] > timedelta(minutes=WARN_GAP_MIN):
                run = []
            run.append((t, d))
            if len(run) >= STALL_ROWS and run[-1][0] - run[0][0] >= timedelta(minutes=STALL_MIN) \
                    and len(run) >= len(best):
                best = list(run)
        if best:
            mins = int((best[-1][0] - best[0][0]).total_seconds() // 60)
            hits.append(_hit("stalled_wait", rule, _norm(msg, 140),
                             f"{rule} waits on the same \"{msg[:100]}\" for {mins} min ({len(best)} asks)",
                             [t for t, _ in best], [_evidence(t, fort, d) for t, d in best[-EVIDENCE:]], fort))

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
    from built_inbox import inbox_hits           # (0.106 built) ordered and never built
    hits += inbox_hits(fort, rows)
    return _combine(hits)


def _combine(hits: list) -> list:
    """One hit per key (a flip on five wells at once is one problem)."""
    out = {}
    for h in hits:
        o = out.get(h["key"])
        if o is None:
            out[h["key"]] = h
            continue
        o["times"] = sorted(set(o["times"]) | set(h["times"]))
        o["evidence"] = sorted(set(o["evidence"]) | set(h["evidence"]))[-EVIDENCE:]
        for k, v in h["extra"].items():
            if isinstance(v, list):
                o["extra"][k] = sorted(set(o["extra"].get(k, [])) | set(v))
    for o in out.values():
        subs = o["extra"].get("subjects") or []
        if len(subs) > 1:
            o["title"] += f" on {len(subs)} subjects: " + "; ".join(subs)[:120]
    return list(out.values())


def _result_stages(r) -> list:
    """[(subject ids, stage, was)] from a result's per-item stages, or its own state/stage."""
    out = []
    if not isinstance(r, dict):
        return out
    for k, v in r.items():
        if not isinstance(v, list):
            continue
        for it in v:
            if isinstance(it, dict) and isinstance(it.get("stage") or it.get("state"), str):
                sub = {x: y for x, y in it.items() if (x == "id" or x.endswith("_id")) and not isinstance(y, (list, dict))}
                if not sub:               # (0.118v) known by its place: two doors of one answer read as one going to and fro (seal_keep)
                    sub = {x: it[x] for x in ("door", "x", "y", "z") if isinstance(it.get(x), int)}
                st = it.get("stage") or it.get("state")
                was = it.get("was")
                out.append(({"list": k, **sub}, STAGE_SAME.get(st, st),
                            STAGE_SAME.get(was, was) if isinstance(was, str) else None))
    if not out:
        for k in ("state", "stage"):
            if isinstance(r.get(k), str):
                out.append(({}, STAGE_SAME.get(r[k], r[k]), None))
                break
    return out


def _fresh_id(xs: list, act: dict) -> str:
    """The result id that is new on (nearly) every row: the action made something new each time."""
    n = len(xs)
    cands = Counter()
    for _, d in xs:
        r = d.get("result")
        if isinstance(r, dict):
            for k, v in r.items():
                if (k == "id" or k.endswith("_id")) and isinstance(v, (int, str)) and act.get(k) != v:
                    cands[k] += 1
    for k, _ in cands.most_common():
        vals = {d["result"].get(k) for _, d in xs if isinstance(d.get("result"), dict)}
        if len(vals) >= FRESH_SHARE * n:
            return k
    return ""


def _repeats(fort: str, repeat: dict) -> list:
    hits = []
    for (rule, typ, sig), xs in repeat.items():
        prm = json.loads(sig)
        names = ",".join(sorted(prm))
        for k in ("recipe", "material"):
            if isinstance(prm.get(k), str):
                names += f":{prm[k]}"
        times = [t for t, _ in xs]
        top, end = _most_in(xs, REPEAT_WINDOW_MIN, REPEAT_GAME_DAYS)
        if top < REPEAT_MIN:
            continue
        lo = max(0, end - top + 1)
        fresh = _fresh_id(xs[lo:end + 1], xs[end][1].get("action") or {})
        shown = sig if len(sig) < 80 else ""
        if fresh:
            nums = [_reason_numbers(d.get("reason")) for _, d in xs[lo:end + 1]]
            if sum(1 for a, b in zip(nums, nums[1:]) if a != b) > 1:
                continue              # the reason's counts move: the orders are doing something
            hits.append(_hit("repeat_no_effect", rule, f"{typ}[{names}]",
                             f"{rule}: {typ} {shown} done ok {top}x in a real hour, a new {fresh} each time",
                             times, [_evidence(t, fort, d) for t, d in xs[max(lo, end - EVIDENCE + 1):end + 1]],
                             fort, {"max_per_hour": top, "fresh": fresh}))
            continue
        if typ in BY_DESIGN:
            continue
        idle = [(t, d) for t, d in xs if not _effect(d.get("result"))]
        if len(idle) < SETTLE_MIN:
            continue
        xs, times = idle, [t for t, _ in idle]
        top, end = _max_in_window(times, SETTLE_WINDOW_MIN)
        if top >= SETTLE_MIN:
            hits.append(_hit("never_settles", rule, f"{typ}[{names}]",
                             f"{rule}: the same {typ} {shown} done ok {top}x in {SETTLE_WINDOW_MIN // 60} h "
                             f"(never settles)", times,
                             [_evidence(t, fort, d) for t, d in xs[max(0, end - EVIDENCE + 1):end + 1]],
                             fort, {"per_window": top}))
    return hits


def _game_day(row) -> float | None:
    d = row.get("date") if isinstance(row.get("date"), dict) else {}
    y, k = d.get("year", 0), d.get("tick")
    return (y * YEAR_TICKS + k) / 1200 if isinstance(y, int) and isinstance(k, int) else None


def _flips(fort: str, choices: dict) -> list:
    hits = []
    for (rule, typ, ids), xs in choices.items():
        changes = []                      # index of each row whose choice differs from the one before
        prev = {}                         # index -> the choice it changed from
        staged = typ.endswith(":stage")
        seen = set()
        for i in range(len(xs)):
            before = xs[i - 1][1] if i else xs[i][3]
            if before is not None:
                seen.add(before)
            binary = json.loads(xs[i][1]).get("stage") in ("open", "closed")
            if before is not None and xs[i][1] != before and (not staged or binary or xs[i][1] in seen):
                changes.append(i)     # a build stage counts only when it goes back: progress isn't a flip
                prev[i] = before
            seen.add(xs[i][1])
        # (0.117) switched off because the cause is over, and nothing for FLIP_QUICK_DAYS: that pair of changes is one event
        # come and gone, not a choice that swings (threat_alert, 819 times: another band each time)
        def reversed_soon(a, b):          # into B at a, back at b, within FLIP_QUICK_MIN
            da, db = _game_day(xs[a][2]), _game_day(xs[b][2])
            return xs[b][1] == prev[a] and xs[b][0] - xs[a][0] < timedelta(minutes=FLIP_QUICK_MIN) \
                and (da is None or db is None or abs(db - da) <= FLIP_QUICK_DAYS)
        calm = set()
        for n, i in enumerate(changes):
            if not CAUSE_OVER.search(str(xs[i][2].get("reason") or "")):
                continue
            nxt = changes[n + 1] if n + 1 < len(changes) else None
            a, b = _game_day(xs[i][2]), _game_day(xs[nxt][2]) if nxt is not None else None
            back = xs[nxt][0] - xs[i][0] < timedelta(minutes=FLIP_QUICK_MIN) if nxt is not None else False
            if nxt is None or (abs(b - a) > FLIP_QUICK_DAYS if a is not None and b is not None else not back):
                # (the change before goes with it, but for one that itself took back the one before that at once)
                calm |= {i} | ({changes[n - 1]} if n and not (n > 1 and reversed_soon(changes[n - 2], changes[n - 1])) else set())
        changes = [i for i in changes if i not in calm]
        if not changes:
            continue
        ctimes = [xs[i][0] for i in changes]
        top, end = _max_in_window(ctimes, FLIP_WINDOW_MIN)
        days = [_game_day(xs[i][2]) for i in changes]
        if None not in days:
            while top >= FLIP_CHANGES and abs(days[end] - days[end - top + 1]) > FLIP_GAME_DAYS:
                top -= 1                  # the last changes of that stretch only
        quick = []                        # a state reversed within FLIP_QUICK_MIN: into B at a, back at b
        for a, b in zip(changes, changes[1:]):
            if reversed_soon(a, b):
                quick.append((a, b))
        if top < FLIP_CHANGES and not quick:
            continue
        sub = json.loads(ids)
        names = ",".join(sorted(sub)) or "-"
        vals = sorted({c for _, c, _, _ in xs}, key=lambda c: -sum(1 for x in xs if x[1] == c))[:2]
        if top >= FLIP_CHANGES:
            sel = changes[max(0, end - EVIDENCE + 1):end + 1]
            how = f"changed {top}x in {FLIP_WINDOW_MIN} min"
        else:
            a, b = quick[-1]
            sel = sorted({max(0, a - 1), a, b})
            how = f"changed and changed back in {int((xs[b][0] - xs[a][0]).total_seconds())} s"
        idwords = {k: v for k, v in sub.items() if k != "list"}
        what = typ.replace(":stage", "'s stage")
        hits.append(_hit("flip", rule, f"{typ}[{names}]",
                         f"{rule}: {what} {json.dumps(idwords) if idwords else ''} {how} ({' / '.join(vals)})",
                         ctimes, [_evidence(xs[i][0], fort, xs[i][2]) for i in sel], fort,
                         {"changes": top, "subjects": [json.dumps(idwords, sort_keys=True)] if idwords else []}))
    return hits


def _warn_phrases(reason: str) -> list:
    """The warning parts of a reason: bracketed asides, quoted DF names and
    numbers out first, then a part that still reads as a warning (capitals,
    WARN_WORDS) is kept, so two beasts' lines give the same phrase."""
    out, reason = [], NO_WARNING.sub("", reason)
    for part in re.split(r"(?<=[.;!])\s+|\s+-\s+|;\s*", reason):
        clean = part
        for _ in range(4):                      # nested: "(2 door(s) on record)"
            nxt = _BRACKETS.sub("", clean)
            if nxt == clean:
                break
            clean = nxt
        full = _norm(_NAMED.sub("<name>", clean), 400)
        p = full[:WARN_KEY_LEN].rstrip(" .;:,")
        if len(p) >= 8 and (_CAPS.search(full) or WARN_WORDS.search(full)) and p not in out:
            out.append(p)
    return out


def deaths_of(fort: str, rows: list, beasts=None) -> list:
    """[(time, class, killer, evidence)] for each citizen's death, each unit once
    (`beasts`: experiment.beast_sightings of the fort's rows, for death_class v2+)."""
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
        out.append((t, X.death_class(ev, beasts, t), killer,
                    f"{t.strftime('%Y-%m-%d %H:%M:%S')} | {fort} | {str(ev.get('name') or '?')[:60]} died: "
                    f"{killer} | {ev.get('cause') or ''}"))
    return out


def detect_deaths(cur: dict, prev: dict, covered: dict | None = None) -> list:
    """cur/prev: {fort: deaths_of(...)} for this window and the one before;
    covered {fort: bool}: whether the journals reach back over the window before
    (else "rising" is not judged there). Counted per fort."""
    hits = []
    for c in X.DEATH_CLASSES:
        for fort in sorted(cur):
            mine = [x for x in cur[fort] if x[1] == c]
            n = len(mine)
            cov = True if covered is None else bool(covered.get(fort))
            before = sum(1 for x in prev.get(fort, []) if x[1] == c) if cov else None
            rising = before is not None and n > before and n >= DEATHS_RISE_MIN
            if not (n >= DEATHS_MIN or rising):
                continue
            top = Counter(x[2] for x in mine).most_common(3)
            kill = ", ".join(f"{k} x{v}" for k, v in top)
            was = f"{before} the window before" if before is not None else "no window before in the journals"
            hits.append(_hit("deaths", c, c, f"{n} citizen deaths by {c.replace('_', ' ')} ({was}); "
                             f"top killers: {kill}", [x[0] for x in mine], [x[3] for x in mine[-EVIDENCE:]], fort,
                             {"window": n, "before": before, "class_version": X.DEATH_CLASS_VERSION}))
    return hits


# --------------------------------------------------------------------------- the store

def load(inbox) -> dict:
    """The store; a new one only where there is none. (0.118v) One that can't be read just now (held by another
    program) is left alone: read as empty it was written over, every mark and count gone. A broken one is set aside."""
    p = Path(inbox) / "suggestions.json"
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(s, dict) and isinstance(s.get("entries"), dict):
            return s
    except FileNotFoundError:
        return {"version": 1, "entries": {}}
    except ValueError:
        pass
    os.replace(p, p.with_name(f"suggestions.broken-{datetime.now():%Y%m%d-%H%M%S}.json"))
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
    store["top"] = [e["id"] for e in _sorted_open(store)[:TOP]]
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
        st_time, was_last = X._time(e.get("state_time")), X._time(e.get("last_seen"))
        built_in, again = e.get("built_in") if e["state"] == "built" else None, 0
        for h in hs:
            f = h["fort"]
            last = X._time(upto.get(f))
            new = [t for t in h["times"] if last is None or t > last]
            added += len(new)
            tv = h.get("tv") or {}
            if tv:
                vs = e.setdefault("versions", {})
                for t in new:
                    v = tv.get(_iso(t), "?")
                    vs[v] = vs.get(v, 0) + 1
            if st_time is not None:
                after_state += sum(1 for t in new if t > st_time and (
                    not built_in or not tv or _vkey(tv.get(_iso(t), "?")) >= _vkey(built_in)))
            again += sum(1 for t in new if was_last is None or t > was_last)
            if h["times"]:
                upto[f] = _iso(max(h["times"]))
                if e["first_seen"] is None or h["times"][0] < X._time(e["first_seen"]):
                    e["first_seen"] = _iso(h["times"][0])
                if e["last_seen"] is None or h["times"][-1] > X._time(e["last_seen"]):
                    e["last_seen"] = _iso(h["times"][-1])
                    if tv:
                        e["last_version"] = tv.get(_iso(h["times"][-1]), "?")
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
        elif e["state"] == "stale" and again:
            _reopen(e, now, f"seen again on {e.get('last_version') or '?'} after it went stale ({again})")
            stats["reopened"] += 1
        store["entries"][key] = e
        stats["new" if fresh else "updated"] += 1
    store["scanned"] = _iso(now)
    return dict(stats)


def _reopen(e, now, what):
    e["state"], e["state_time"], e["since_state"] = "open", _iso(now), 0
    e["why"] = what
    _note(e, now, what)


def watch(store: dict, name: str, rows: list, timeline: list) -> None:
    """Adds the game time in these rows (time, row) to store["watched"][fort]["years"][version].
    Each stretch once: only rows after the last one counted; hourly scans overlap."""
    w = store.setdefault("watched", {}).setdefault(name, {"upto": None, "years": {}})
    upto, prev = X._time(w.get("upto")), None
    for t, d in rows:
        date = d.get("date") if isinstance(d.get("date"), dict) else {}
        y, k = date.get("year"), date.get("tick")
        if not isinstance(y, int) or not isinstance(k, int):
            continue
        at = (y * YEAR_TICKS + k, d.get("fort"))
        if prev is not None and (upto is None or t > upto) and at[1] == prev[1] and 0 < at[0] - prev[0] <= WATCH_GAP_TICKS:
            v = version_at(timeline, t)
            w["years"][v] = round(w["years"].get(v, 0) + (at[0] - prev[0]) / YEAR_TICKS, 6)
        prev = at
    if rows and (upto is None or rows[-1][0] > upto):
        w["upto"] = _iso(rows[-1][0])


def _years_after(store: dict, version: str, forts=None) -> float:
    """Fort-years watched on versions newer than `version`, in these forts (None: all)."""
    return sum(n for f, w in (store.get("watched") or {}).items() if forts is None or f in forts
               for v, n in (w.get("years") or {}).items() if v != "?" and _vkey(v) > _vkey(version))


def _retired(store: dict, forts) -> bool:
    """(0.118v) None of these forts was watched in the last RETIRED_DAYS before the newest look at any fort. (One year
    played on a newer version and then no more kept an entry open for ever: too few of its own, and not none.)"""
    seen = {f: t for f, w in (store.get("watched") or {}).items() if (t := X._time(w.get("upto")))}
    own = [seen[f] for f in forts if f in seen]
    return bool(own) and max(own) < max(seen.values()) - timedelta(days=RETIRED_DAYS)


def close_stale(store: dict, now: datetime) -> int:
    """The open entries nobody has seen on newer versions for long enough: "stale" (never deleted)."""
    n = 0
    for e in store["entries"].values():
        last = e.get("last_version") or "?"
        if e.get("state") != "open" or last == "?":     # (seen on no known version: nothing is "newer" than that)
            continue
        k = STALE_DEATHS if e.get("detector") == "deaths" else 1
        own, every = _years_after(store, last, e.get("forts") or []), _years_after(store, last)
        gone = own < STALE_YEARS * k and (own == 0 or _retired(store, e.get("forts") or []))
        if own >= STALE_YEARS * k or (gone and every >= STALE_YEARS_ANY * k):
            years, whose = (every, "all forts (its own no longer run)") if gone else (own, "its forts")
            why = f"last seen on {last}; not in {years:.1f} fort-years on newer versions in {whose}"
            e["state"], e["state_time"], e["since_state"], e["why"] = "stale", _iso(now), 0, why
            _note(e, now, "stale: " + why)
            n += 1
    return n


def find(store: dict, key: str) -> dict | None:
    es = store["entries"]
    if key in es:
        return es[key]
    m = [e for e in es.values() if e.get("id") == key] or [e for k, e in es.items() if k.startswith(key)]
    return m[0] if len(m) == 1 else None


def mark(store: dict, key: str, state: str, why: str, now: datetime, built_in: str = "") -> dict:
    e = find(store, key)
    if e is None:
        raise KeyError(key)
    e["state"], e["why"], e["state_time"], e["since_state"] = state, why, _iso(now), 0
    e.pop("built_in", None)
    if state == "built" and built_in:
        e["built_in"] = built_in
    _note(e, now, f"marked {state}{' in ' + built_in if built_in else ''}: {why}" if why else f"marked {state}")
    return e


def _versions(store) -> list:
    """Every version an entry was seen on or a fort was watched on, the newest first ("?" last)."""
    vs = {v for e in store["entries"].values() for v in (e.get("versions") or {})}
    vs |= {v for w in (store.get("watched") or {}).values() for v in (w.get("years") or {})}
    return sorted(vs, key=_vkey, reverse=True)


def _sorted_open(store):
    """Open entries by what recurs on the newest version, then on the one before it, and so on;
    the all-time count last (old noise led the list with counts from versions long gone)."""
    es, vs = [e for e in store["entries"].values() if e.get("state") == "open"], _versions(store)
    es.sort(key=lambda e: e.get("last_seen") or "", reverse=True)
    es.sort(key=lambda e: [-int((e.get("versions") or {}).get(v) or 0) for v in vs] + [-int(e.get("count") or 0)])
    es.sort(key=lambda e: e.get("detector") in LOW_RANK)
    return es


def _vkey(v):
    return [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-]", v)] if v != "?" else [-2]


def _versions_text(e: dict) -> str:
    vs = sorted((e.get("versions") or {}).items(), key=lambda kv: _vkey(kv[0]), reverse=True)
    last = e.get("last_version") or "?"
    cur = " (the current bridge)" if CURRENT and last == CURRENT else (
        f" (current is {CURRENT})" if CURRENT else "")
    return ", ".join(f"{v} x{n}" for v, n in vs) + f"; last on {last}{cur}"


def render(store: dict) -> str:
    out = ["# Suggestions for the local AI", "",
           f"Written by brain/suggest_inbox.py (no tokens) at {store.get('scanned') or '?'}. "
           "Mark one: `python brain/suggest_inbox.py mark <id> built|rejected|open --why \"...\" --inbox <dir>`.", ""]
    op = _sorted_open(store)
    seen_on = _versions(store)
    out += [f"## Open ({len(op)})", ""]
    if op and seen_on and seen_on[0] != "?":
        out += [f"By what recurs on {seen_on[0]}, the newest version run, then on the ones before it.", ""]
    if not op:
        out += ["- none", ""]
    for e in op:
        out += [f"### [{e['id']}] {e.get('title') or e['key']}", "",
                f"- detector: {e['detector']}; rule: {e['rule']}; forts: {', '.join(e['forts'])}; "
                f"count: {e['count']}; first {e['first_seen']}, last {e['last_seen']}",
                f"- key: `{e['key']}`"]
        if e.get("versions"):
            out.append(f"- bridge: {_versions_text(e)}")
        if e.get("why"):
            out.append(f"- note: {e['why']}")
        out.append(f"- suggested look: {e.get('look', '')}")
        out += ["- evidence:"] + [f"    - {x}" for x in e.get("evidence") or []] + [""]
    done = [e for e in store["entries"].values() if e.get("state") in ("built", "rejected")]
    done.sort(key=lambda e: e.get("state_time") or "", reverse=True)
    old = sorted((e for e in store["entries"].values() if e.get("state") == "stale"),
                 key=lambda e: e.get("state_time") or "", reverse=True)
    out += [f"## Stale ({len(old)}): closed by themselves, open again when seen", ""]
    out += [f"- [{e['id']}] {(e.get('title') or e['key'])[:120]} -- {e.get('why') or ''}" for e in old] or ["- none"]
    out += ["", f"## Built or rejected ({len(done)})", ""]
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


def scan(forts: dict, keeper: dict, since: datetime, until: datetime, store: dict | None = None) -> list:
    """forts {letter: folder}, keeper {letter: log}: every hit in [since, until]; with a store the
    game time seen is added to it (watch)."""
    hits, cur, prev, cov = [], {}, {}, {}
    span = until - since
    for name, folder in sorted(forts.items()):
        if folder is None:
            continue
        all_rows = sorted(RD.rows(folder, since - span, until), key=lambda x: x[0])
        cut = bisect_left([t for t, _ in all_rows], since)
        now_rows, old_rows = all_rows[cut:], all_rows[:cut]
        hits += detect_fort(name, now_rows, RD.quiet_lines(keeper.get(name), since, until))
        if store is not None:
            watch(store, name, now_rows, bridge_timeline(keeper.get(name)))
        beasts = X.beast_sightings([d for _, d in all_rows])
        cur[name], prev[name] = deaths_of(name, now_rows, beasts), deaths_of(name, old_rows, beasts)
        cov[name] = bool(old_rows) and old_rows[0][0] <= since - span * COVER_SHARE
    hits += detect_deaths(cur, prev, cov)
    return tag_versions(hits, {name: bridge_timeline(keeper.get(name)) for name in forts})


_CONNECTED = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\].*?Connected: bridge ([0-9][0-9A-Za-z.\-]*)")


def bridge_timeline(keeper_log) -> list:
    """[(time, version)] from a keeper log and its rotated siblings
    (unattended.log, unattended.old.log, unattended.old2.log ...), sorted."""
    if keeper_log is None:
        return []
    p = Path(keeper_log)
    files = [p] + sorted(p.parent.glob(p.stem + ".old*" + p.suffix)) if p.suffix else [p]
    out = set()
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if "Connected: bridge" not in line:
                        continue
                    m = _CONNECTED.match(line.replace("\x00", ""))
                    if m:
                        try:
                            out.add((datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"), m.group(2).rstrip(".,")))
                        except ValueError:
                            pass
        except OSError:
            continue
    return sorted(out)


def version_at(timeline: list, t: datetime) -> str:
    """The bridge connected at t: the last Connected line at or before it ("?" if none)."""
    i = bisect_left([x for x, _ in timeline], t + timedelta(microseconds=1))
    return timeline[i - 1][1] if i else "?"


def tag_versions(hits: list, timelines: dict) -> list:
    """Each hit's times -> {iso time: bridge version} (hit["tv"])."""
    for h in hits:
        tl = timelines.get(h["fort"]) or []
        h["tv"] = {_iso(t): version_at(tl, t) for t in h["times"]}
    return hits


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
    mk.add_argument("state", choices=("built", "rejected", "open", "stale"))
    mk.add_argument("--why", default="")
    mk.add_argument("--in", dest="built_in", default="")
    mk.add_argument("--inbox", required=True)
    ms = sub.add_parser("marks")
    ms.add_argument("file")
    ms.add_argument("--inbox", required=True)
    tp = sub.add_parser("top")
    tp.add_argument("--inbox", required=True)
    tp.add_argument("-n", type=int, default=TOP)
    ls = sub.add_parser("list")
    ls.add_argument("--inbox", required=True)
    ls.add_argument("--state", choices=("open", "built", "rejected", "stale"))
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
        if store.get("scanned") and forts and not any(f is not None and f.is_dir() for f in forts.values()):
            # (0.118v) nothing was read: told as a failure, and the inbox keeps the time of its last true look
            print("suggest_inbox: no fort could be read: the inbox is left as it was", file=sys.stderr)
            return 1
        hits = scan(forts, keeper, since, until, store)
        st = merge(store, hits, now)
        gone = close_stale(store, now)
        save(a.inbox, store)
        op = sum(1 for e in store["entries"].values() if e.get("state") == "open")
        print(f"suggest_inbox: {len(hits)} hit(s) from {len(forts)} fort(s), {since:%Y-%m-%d %H:%M} to "
              f"{until:%Y-%m-%d %H:%M}; new {st.get('new', 0)}, updated {st.get('updated', 0)}, "
              f"reopened {st.get('reopened', 0)}, stale {gone}; {op} open -> {Path(a.inbox) / 'Suggestions.md'}")
        return 0
    if a.cmd == "mark":
        try:
            e = mark(store, a.key, a.state, a.why, now, a.built_in)
        except KeyError:
            print(f"no single suggestion matches {a.key!r}", file=sys.stderr)
            return 1
        save(a.inbox, store)
        print(f"[{e['id']}] {e['state']}: {e.get('title') or e['key']}")
        return 0
    if a.cmd == "marks":
        done, missing = 0, []
        for m in json.loads(Path(a.file).read_text(encoding="utf-8")):
            if m.get("state") not in ("built", "rejected", "open", "stale"):
                raise SystemExit(f"no such state: {m!r}")
            try:
                mark(store, m["id"], m["state"], m.get("why") or "", now, m.get("in") or "")
                done += 1
            except KeyError:
                missing.append(m["id"])
        save(a.inbox, store)
        print(f"suggest_inbox: {done} marked" + (f"; not in this inbox: {', '.join(missing)}" if missing else ""))
        return 0
    if a.cmd == "top":
        vs = _versions(store)
        for e in _sorted_open(store)[:a.n]:
            print(f"[{e['id']}] x{(e.get('versions') or {}).get(vs[0], 0) if vs else 0} on {vs[0] if vs else '?'} "
                  f"(x{e['count']} in all) {','.join(e['forts'])}: {e.get('title') or e['key']}")
        return 0
    es = (_sorted_open(store) if a.state in (None, "open") else []) + sorted(
        (e for e in store["entries"].values() if e.get("state") != "open" and a.state in (None, e.get("state"))),
        key=lambda e: -int(e.get("count") or 0))
    for e in es:
        print(f"[{e['id']}] {e['state']:8} x{e['count']:<5} {','.join(e['forts']):6} "
              f"{(e.get('last_version') or '?'):10} {e.get('title') or e['key']}")
    if not es:
        print("no suggestions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
