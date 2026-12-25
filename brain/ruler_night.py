"""The ruler's first live night, checked from both ends (docs/overnight.md, "One fort with the live ruler").
Reads files only; no model is asked and no token spent, by either command.

    python "C:\\...\\DF-AI-F\\brain\\ruler_night.py"            both, evening and morning: the page of the last night if there
                                                         was one, then the check for the next
    python "C:\\...\\DF-AI-F\\brain\\ruler_night.py" before [--hours 9] [--want <version>]
    python "C:\\...\\DF-AI-F\\brain\\ruler_night.py" after  [--hours 24] [--logs <a bench run's folder>]

before  GO, or what is missing: only this fort has ruler_mode live, its settings as advised, one version
        everywhere, room in the purse, and who would pay (Claude Code asked the same way each call asks it:
        backends._signed_in), and which models it will ask for. --hours: how long the night is.
after   one page from the fort's own files: what the first live night was to show, the calls, their models and
        tokens (ruler-log.jsonl, the purse), every lease, the signs that stop a work and which of them did, the decrees (the book in memory.json), who died and what the game refused meanwhile (the journal).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

DAY, YEAR = 1200, 403200
CAP = 150_000                    # advised for the first night: tokens a calendar day...
SHARE = 0.9                      # ...and the ruler's part of it
ENOUGH = 20_000                  # a founding and two councils
FORTS = re.compile(r"DF-AI(-[A-Z])?")
DECREES = ("give_room", "name_hall", "name_squad", "place_slabs", "engrave_memorials")        # ruler_push.decree_step's
# why no answer came, when nothing was sent (the purse's and ruler_ask's own words; ruler_ask.UNSENT beside them)
HELD = {"daily budget", "night budget", "provider cooldown", "call in flight", "clock moved back", "purse unavailable",
        "the ruler is switched off", "stopped", "no thread"}


def _json(path):
    """(what the file holds or None, why not). Read as the overseer reads it: plain UTF-8."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None, "is missing or cannot be read"
    if raw.startswith(b"\xef\xbb\xbf"):
        return None, "was saved as \"UTF-8 with BOM\": the AI cannot read it so. Save it as plain UTF-8"
    try:
        v = json.loads(raw.decode("utf-8"))
    except ValueError:
        return None, "is not whole (a comma or a quote missing?)"
    return (v, "") if isinstance(v, dict) else (None, "holds no settings")


def _first(path, pattern) -> str:
    try:
        m = re.search(pattern, Path(path).read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        m = None
    return m.group(1) if m else "?"


def purse_dir(cfg: dict, root: Path) -> Path:
    """ruler_ask.folder, for another fort's folder than the one this runs in."""
    import tokens
    own = cfg.get("ruler_dir")
    return Path(own) if isinstance(own, str) and own.strip() else tokens.pc_file_from(cfg, root).parent


def purse(folder: Path):
    """The purse's book as it lies there (never written here, unlike ruler_purse.today), or None."""
    import ruler_purse
    path = folder / ruler_purse.BOOK_NAME
    got = [ruler_purse._read(p)[0] for p in (path, path.with_suffix(path.suffix + ".bak"))]
    return max((b for b in got if b), key=lambda b: b["revision"], default=None)


def _window_hours(cfg: dict) -> float:
    import ruler_loop
    v = cfg.get("ruler_window_h")
    return v if type(v) in (int, float) and v >= 0 else ruler_loop.CONFIG["ruler_window_h"]


def most_in(book, hours: float, since: float = 0) -> int:
    """(0.111) The most tokens the purse gave out in any so many hours that end at `since` or later, midnight or not."""
    rows = [r for r in (book or {}).get("recent") or [] if isinstance(r, list) and len(r) == 2]
    return max((sum(n for t, n in rows if 0 <= at - t < hours * 3600) for at, _n in rows if at >= since), default=0)


# --- before ---------------------------------------------------------------------------------------

OFFERED: list = []                 # (0.112) the models of the plan, as the last signed_in() was told


def signed_in() -> str:
    """"" when a claude.ai plan would pay; else why the ruler's calls would stop. Nothing goes to a model."""
    import backends
    import ruler_call
    OFFERED.clear()

    async def ask():
        from claude_agent_sdk import ClaudeAgentOptions
        return await backends._signed_in(backends._options(
            ClaudeAgentOptions, [{"tools": []}], disallowed_tools=["*"], max_turns=1, permission_mode="dontAsk",
            setting_sources=[], cwd=str(backends.SANDBOX), mcp_servers={}, strict_mcp_config=True))
    try:
        backends.SubscriptionBackend({})             # (takes every paid door out of this process first)
        import ruler_ready
        OFFERED[:] = ruler_ready.offered(asyncio.run(asyncio.wait_for(ask(), 60)))
    except backends.BackendUnavailable:
        return "backend unavailable"
    except Exception as e:  # noqa: BLE001  (never its text: it may hold a credential)
        return ruler_call.PAID_KEY if getattr(e, "paid_key", False) is True else ruler_call._kind_of(e)
    return ""


def auth_status() -> dict | None:
    """`claude auth status`, only the fields that name nobody; None when it gave no answer."""
    import shutil

    import ruler_call
    exe = shutil.which("claude")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "auth", "status"], capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
                             env=ruler_call._env(), creationflags=ruler_call._NO_WINDOW).stdout
        d = json.loads(out.decode("utf-8", "replace"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    keep = ("loggedIn", "authMethod", "apiProvider", "subscriptionType", "loginExpiresAt")
    return {k: d[k] for k in keep if k in d} if isinstance(d, dict) else None


NAMES = re.compile(r"(fable|opus|sonnet|haiku|claude-[a-z0-9.-]+)", re.I)     # as Claude Code takes them


def models(cfg: dict) -> dict:
    """{"founding": name, "council": name}: whom his calls ask for (config.json, else ruler_loop's own)."""
    import ruler_loop
    out = {}
    for kind in ("founding", "council"):
        v = cfg.get(f"ruler_model_{kind}")
        out[kind] = v if type(v) is str else ruler_loop.CONFIG[f"ruler_model_{kind}"]
    return out


def _login(now: float, hours: float) -> tuple[list, list, list]:
    import ruler_card
    good, bad, notes = [], [], []
    why, d = signed_in(), auth_status()
    if why:
        bad.append("sign-in: " + ruler_card.trouble_words(why))
    else:
        good.append("sign-in: your claude.ai plan would pay (asked as every call asks it, no tokens)")
    if d is None:
        notes.append("`claude auth status` gave no answer: when the sign-in ends is not known")
        return good, bad, notes
    if not why and (d.get("loggedIn") is not True or d.get("authMethod") != "claude.ai" or d.get("apiProvider") != "firstParty"):
        bad.append("sign-in: `claude auth status` does not show a claude.ai sign-in. Run claude, type /login")
    try:
        end = datetime.fromisoformat(str(d["loginExpiresAt"]).replace("Z", "+00:00"))
        end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
    except (KeyError, ValueError):
        notes.append("`claude auth status` does not say when the sign-in ends")
        return good, bad, notes
    words, stop = f"{end.astimezone():%d %b %H:%M}", end.timestamp()
    if stop <= now:
        bad.append(f"sign-in: it ended {words}. Run claude, type /login")
    elif stop < now + hours * 3600:
        notes.append(f"the sign-in ends {words}, BEFORE the night is over. Whether it renews by itself is not known: sign in "
                     "again now (claude, then /login), or the ruler may fall silent then (the fort plays on)")
    else:
        good.append(f"sign-in: good until {words}, after the night's end")
    return good, bad, notes


def before(root: Path, hours: float = 9, want: str = "", now: float | None = None) -> tuple[bool, list[str]]:
    import ruler_ready
    import tokens
    now = time.time() if now is None else now
    good, bad, notes = [], [], []
    folders = sorted({p for p in root.parent.iterdir() if p.is_dir() and FORTS.fullmatch(p.name)} | {root})
    versions, others = {}, 0
    for p in folders:
        a = _first(p / "brain" / "expected_bridge.py", r'^EXPECTED_BRIDGE_VERSION = "(.+)"')
        b = _first(p / "lua" / "ai-bridge.lua", r"^BRIDGE_VERSION = '(.+)'")
        versions[p.name] = a if a == b else f"{a} with {b} on the game's side"
        if p == root:
            continue
        others += 1
        c, why = _json(p / "config.json")
        if c is None:
            bad.append(f"{p.name}: config.json {why}, so nobody can say its ruler is off")
        elif c.get("ruler_mode", "off") != "off":
            bad.append(f'{p.name}: "ruler_mode" is {json.dumps(c["ruler_mode"])}; only {root.name} may have a ruler tonight: "off"')
    same = set(versions.values())
    if len(same) > 1 or not re.fullmatch(r"[\d.]+", next(iter(same))) or want and same != {want}:
        bad.append(f"version: {', '.join(f'{k} {v}' for k, v in versions.items())} (want {want or 'one'} everywhere)")
    else:
        good.append(f"version: {same.pop()} in {len(versions)} folder(s)")

    cfg, why = _json(root / "config.json")
    if cfg is None:
        bad.append(f"{root.name}: config.json {why}")
        cfg = {}
    else:
        wrong = []
        if cfg.get("ruler_mode") != "live" or cfg.get("ruler_on", True) is not True:
            wrong.append('"ruler_mode": "live"' + ("" if cfg.get("ruler_on", True) is True else ' and no "ruler_on" line'))
        if cfg.get("strategist_backend") != "subscription":
            wrong.append('"strategist_backend": "subscription"')
        cap = cfg.get("pc_token_cap")
        if type(cap) is not int or not 0 < cap <= CAP:
            wrong.append(f'"pc_token_cap": {CAP}')
        if type(cfg.get("ruler_works_rows")) not in (int, float) or cfg["ruler_works_rows"] != 0:
            wrong.append('"ruler_works_rows": 0')
        if type(cfg.get("ruler_day_share", SHARE)) not in (int, float) or cfg.get("ruler_day_share", SHARE) > SHARE:
            wrong.append('no "ruler_day_share" line')
        wrong += ruler_ready.loose(cfg)
        off = cfg.get("switches_off")
        off = [x for x in off if str(x).startswith("ruler")] if isinstance(off, list) else []
        if off:
            wrong.append(f'"switches_off" without {", ".join(map(str, off))}')
        bad += [f"{root.name}: config.json needs {w}" for w in wrong]
        if not wrong:
            good.append(f"{root.name}: ruler_mode live, subscription, {cap:,} tokens a day, no great works")
            if others and not any("ruler_mode" in x or "its ruler" in x for x in bad):
                good.append(f"the other {others} fort(s): no ruler")
    who = models(cfg)
    odd = [f'"ruler_model_{k}": {json.dumps(v)}' for k, v in who.items() if not NAMES.fullmatch(v)]
    if odd:
        bad.append(f"models: {', '.join(odd)} is no model's name (opus, sonnet, haiku, or a full claude-... name)")
    else:
        good.append(f"models: {who['founding']} for the founding, {who['council']} for each council")
    try:
        age = now - (root / "logs" / "heartbeat").stat().st_mtime
    except OSError:
        age = None
    if age is not None and age < 120:
        bad.append(f"{root.name}: its keeper is running, and settings are read when it starts. Stop it (S), then start it again "
                   "after this check says GO")

    cap = cfg.get("pc_token_cap")
    ceiling = int((cap if type(cap) is int and 0 < cap <= CAP else CAP) * SHARE)
    book, today = purse(purse_dir(cfg, root)), datetime.fromtimestamp(now).date().isoformat()
    day = (book or {}).get("days", {}).get(today) or {}
    used = tokens._read_day(tokens.pc_file_from(cfg, root))
    forts = used.get("forts") if used.get("day") == today and isinstance(used.get("forts"), dict) else {}
    rest = sum(v for k, v in forts.items() if type(v) is int and not str(k).startswith("ruler:"))
    left = 0 if day.get("spent") else max(0, ceiling - rest - day.get("used", 0))
    # (0.111) the same cap for a night: what the last twenty hours took is not there for this one
    hard, window = cfg.get("ruler_hard_cap_on", True) is True, _window_hours(cfg)
    if hard and book:
        import ruler_purse
        left = min(left, max(0, ceiling - ruler_purse._lately(book, now, window * 3600)))
    if book and book["blocked_until_s"] > now:
        bad.append(f"purse: it rests until {datetime.fromtimestamp(book['blocked_until_s']):%d %b %H:%M}: the subscription's limit "
                   "was reached, or a call would have cost extra")
    if left < ENOUGH:
        bad.append(f"purse: only {left:,} tokens left today (a founding and two councils want about {ENOUGH:,}): begin after midnight")
    else:
        good.append(f"purse: {left:,} of {ceiling:,} tokens left for the ruler today")
    if (datetime.fromtimestamp(now) + timedelta(hours=hours)).date().isoformat() != today:
        notes.append(f"the night passes midnight, where the day's count begins again: "
                     + (f"the cap holds all the same, at most {ceiling:,} tokens in any {window:g} hours" if hard and window >= hours
                        else f"at most {left + ceiling:,} tokens in all"))
    g, b, n = _login(now, hours)
    good, bad, notes = good + g, bad + b, notes + n
    if not odd and not any(x.startswith("sign-in: ") for x in b):
        g, b, n = ruler_ready.models(who, OFFERED)
        good, bad, notes = good + g, bad + b, notes + n
    g, n = ruler_ready.menu(root)
    good, notes = good + g, notes + n
    notes.append('not seen from here: that "extra usage" is off in your claude.ai settings (look there yourself), and that a real '
                 "answer comes (check_ai.py --ruler --spend-tokens asks each model for one line; that spends a little)")
    lines = [f"Before the night: {root.name}, {hours:g} hours. Nothing is asked of a model, no token is spent."] + ruler_ready.four(good, bad, notes) + [""] + [f"  ok       {x}" for x in good] \
        + [f"  note     {x}" for x in notes] + [f"  MISSING  {x}" for x in bad]
    return not bad, lines + ["GO" if not bad else f"NOT YET: {len(bad)} thing(s) missing"]


# --- after ----------------------------------------------------------------------------------------

def _tick(r) -> int | None:
    d = r.get("date")
    return d["year"] * YEAR + d["tick"] if isinstance(d, dict) and type(d.get("year")) is int and type(d.get("tick")) is int else None


def _when_words(r) -> str:
    d = r.get("date") or {}
    return f"{d.get('day')} {d.get('month')} {d.get('year')}"


def _time(r):
    import experiment
    return experiment._time(r.get("time"))


def _in(r, spans) -> bool:
    """Does a journal line lie in one of these leases? (On its last tick the plan is the next one's.)"""
    import death_ledger
    at, t = _time(r), _tick(r) if r.get("date") else death_ledger.tick_of(r.get("event"))
    return at is not None and any(a <= at <= b and (t is None or first <= t < last) for a, b, first, last in spans)


def leases(log: list[dict], rows=()) -> list[dict]:
    """Each lease told in the ruler's log, {"open", "close"} (either may lie outside the hours looked at);
    "undone": an older save was loaded since it began. `rows`: the journal, whose dates show the game going
    back also while the ruler had nothing to tell."""
    out, last = [], None
    for r in sorted([*log, *rows], key=lambda r: str(r.get("time"))[:19]) if rows else log:
        t = _tick(r)
        if t is not None and last is not None and t < last - DAY:
            for x in out:
                if (_tick(x["open"] or x["close"]) or 0) > t:
                    x.setdefault("undone", r)
                elif x["close"] and (_tick(x["close"]) or 0) > t:
                    x["close"] = None
        last = t if t is not None else last
        if r.get("event") == "opened" and isinstance(r.get("lease"), dict):
            out.append({"id": r["lease"].get("id"), "open": r, "close": None})
        elif r.get("event") == "closed" and isinstance(r.get("row"), dict):
            i = r["row"].get("id")
            x = next((x for x in reversed(out) if x["id"] == i and not x["close"] and not x.get("undone")), None)
            if x is None:
                out.append(x := {"id": i, "open": None, "close": None})
            x["close"] = r
    return out


def _sent(r) -> bool:
    """A line of a call that surely went out. ("dropped" is not: after an older save was loaded it may tell of
    a call answered before; one paid for and lost shows in the purse, see _tokens.)"""
    import ruler_ask
    return r.get("event") == "answer" or r.get("event") == "no_answer" and r.get("why") not in HELD | ruler_ask.UNSENT


def _useless(log: list[dict], answers: list[dict]) -> int:
    """Answers nothing came of (since 0.110 the line itself says so)."""
    told = {(str(r.get("date")), "council" if r["event"] == "council" else "founding") for r in log
            if r.get("event") in ("council", "founded") and r.get("by") == "live"}
    return sum(r["used"] is False if "used" in r else (str(r.get("date")), r.get("of")) not in told for r in answers)


WANTED = {"councils": 6, "valid": 0.9, "works": 2}            # the first live night (plan, 4.6)


def _wanted(log, ended, refused_n: int, over: bool) -> list[str]:
    """What the first live night was to show, each with its number and yes or no."""
    answers = [r for r in log if r.get("event") == "answer"]
    councils = sum(r.get("of") == "council" for r in answers)
    valid = len(answers) - _useless(log, answers)
    works = sum(r.get("result") == "met" and bool(r.get("did")) for r in ended)

    def line(ok, words):
        return f"- {'YES' if ok else 'NO '} {words}"
    return [line(councils >= WANTED["councils"], f"{WANTED['councils']} councils answered: {councils}"),
            line(bool(answers) and valid >= WANTED["valid"] * len(answers), f"9 answers of 10 could be used: {valid} of {len(answers)}"),
            line(works >= WANTED["works"], f"{WANTED['works']} works finished by his own steps: {works}"),
            line(not refused_n, "no step for survival or defence refused while he had a work open: "
                 + (f"{refused_n} kind(s) to look at, below" if refused_n else "none")),
            line(not over, "the tokens stayed under the cap")]


def _stops(ended, log) -> list[str]:
    """Every sign that ends a work (ruler_lease.STOP_CODES), and how often it did; the pauses beside them."""
    import ruler_card
    from ruler_lease import STOP_CODES
    # (a sign from the game's side ends a work as "stopped" or, for danger and the dead, "danger")
    def code_of(r):                      # ("food_low; the fort hurried it")
        code = str(r.get("why") or "").partition(";")[0]
        return code if code in STOP_CODES else None
    n = Counter(code_of(r) or "suspended too long" for r in ended if r.get("result") in ("stopped", "danger") or code_of(r))
    out = [f"- {code}: {ruler_card.STOPS.get(code, 'held back too long')}: ended {k} work(s)" for code, k in n.most_common()]
    rest = [f"{c} ({ruler_card.STOPS.get(c, c)})" for c in sorted(STOP_CODES) if c not in n]
    out.append(("Not once: " if out else "None ended a work. Watched for: ") + ", ".join(rest) + ".")
    waits = sum(r.get("event") == "suspended" for r in log)
    if waits:
        out.append(f"(Danger, or dwarves dying, held a work back {waits} time(s); it goes on when that is over.)")
    return out


def _wrong(problem) -> str:
    """(0.111) A check's words (ruler_turn) for the owner."""
    p = str(problem)
    for known, said in (("malformed or cut", "it broke off in the middle"), ("requires one object", "it was no answer in the form asked for"),
                        ("more than one object", "it held two answers"), ("unreadable", "it could not be read"), ("duplicate key", "it said the same thing twice"),
                        ("offered", "it chose what was not offered"), ("requires a list", "a part of it had the wrong form")):
        if known in p:
            return said
    return "a part of it had the wrong form"


def _calls(log: list[dict], live: bool, card: dict) -> list[str]:
    import ruler_card
    answers = [r for r in log if r.get("event") == "answer"]
    lost = [r for r in log if r.get("event") in ("no_answer", "dropped")]
    if not live and not answers and not lost:
        return ["The AI was never asked: this fort's chooser is the free one, which costs nothing."]
    out, sent = [], [r for r in lost if _sent(r)]
    useless = _useless(log, answers)
    by = Counter()
    for r in answers:
        by[str(r.get("of"))] += r["tokens"] if type(r.get("tokens")) is int else 0
    n = Counter(str(r.get("of")) for r in answers)
    kinds = ", ".join(f"{v} {k} ({by[k]:,} tokens)" for k, v in n.items())
    out.append(f"{len(answers) + len(sent)} call(s) made, {len(answers)} answered" + (f": {kinds}" if kinds else "")
               + (f"; {useless} answer(s) could not be used" if useless else "")
               + (f"; {v} thing(s) in them refused as off its menu or badly formed"
                  if (v := sum(len(r.get("problems") or []) for r in answers)) else "") + ".")
    wrong = Counter(w for r in answers if r.get("used") is False for w in {_wrong(p) for p in (r.get("problems") or [])[:1]})
    if wrong:
        out.append("What was wrong with them: " + "; ".join(f"{w} ({k})" for w, k in wrong.most_common()) + ". Nothing of them was carried out.")
    who = Counter((str(r.get("of")), r["model"]) for r in answers if r.get("model"))
    if who:
        out.append("Models: " + ", ".join(f"{m} answered {k} {kind} call(s)" for (kind, m), k in who.items()) + ".")
    dropped = [r for r in lost if r["event"] == "dropped"]
    for words, rows in (("failed", sent), ("given up", dropped),
                        ("held back before anything was sent", [r for r in lost if r not in sent and r not in dropped])):
        for why, k in Counter(str(r.get("why")) for r in rows).most_common():
            out.append(f"{k} {words}: {ruler_card.trouble_words(why) or why}.")
    if not answers:
        why = card.get("trouble") or card.get("waiting")
        out.append("NO ANSWER OF THE AI CAME" + (f": {why}" if why else "") + ".")
    return out


def _tokens(book, answered: int, days: set, live: bool, share: float, every: list[dict]) -> list[str]:
    if book is None:
        return ["No purse found: the tokens above are all that is known."] if live else []
    out, counted = [], 0
    for day, d in sorted(book["days"].items()):
        if day in days and (d["used"] or live):
            forts = ", ".join(f"{k} {v:,}" for k, v in d["by_fort"].items())
            over = " OVER THE CAP" if d["used"] > book["ceiling"] else ""
            counted += d["used"]
            out.append(f"Purse, {day}: {d['used']:,} of {book['ceiling']:,} tokens the ruler may use a day ({share:.0%} of the cap), "
                       f"{d['calls']} call(s){f' ({forts})' if forts else ''}.{over}")
    if live and not out:
        out.append("Purse: nothing on these days (it keeps the last two days only).")
    kept = {k: d for k, d in book["days"].items() if k in days}
    told = sum(_sent(r) and str(r.get("time"))[:10] in kept for r in every)
    more = sum(d["calls"] for d in kept.values()) - told
    if more > 0 and len({f for d in kept.values() for f in d["by_fort"]}) == 1:
        out.append(f"{more} MORE CALL(S) PAID FOR, WITHOUT AN ANSWER IN THE RULER'S LOG: an older save was loaded, or the keeper "
                   "stopped, while they were out. Nothing came of them.")
    if counted > answered:
        out.append(f"({counted - answered:,} more than the answers above say: calls without a count are charged their estimate, "
                   "and the purse counts whole days and every fort.)")
    if book["blocked_until_s"] > time.time():
        out.append(f"The purse rests until {datetime.fromtimestamp(book['blocked_until_s']):%d %b %H:%M}: a limit was reached.")
    return out


def _lease_lines(x: dict, card: dict, steps: dict) -> list[str]:
    import ruler_card as C
    a, b = (x["open"] or {}).get("lease") or {}, (x["close"] or {}).get("row")
    name = C.full_name(b if b and not a else a)
    when = (f"from {_when_words(x['open'])}" if x["open"] else "begun earlier") + (f" to {_when_words(x['close'])}" if x["close"] else "")
    row, now = (b or a).get("row"), card.get("now") if isinstance(card.get("now"), dict) else {}
    if x.get("undone"):
        return [f"- {name}, {when}: UNDONE, an older save was loaded."]
    if b:
        start, target, got, did = b.get("from"), b.get("to"), b.get("got"), b.get("did") or 0
        kept = C.result_words(b)
    else:
        mine = now.get("name") == a.get("name")
        start, target, did = a.get("start"), a.get("target"), now.get("did") or 0 if mine else 0
        got = now.get("last") if mine else None
        kept = "STILL OPEN" + (f", {now.get('days_left')} days left" + (", waits for the danger to end" if now.get("waits") else "")
                               if mine else "")
        if mine and now.get("work"):
            kept += f" ({now['work']})"
    said = f"{C.count(target, row)} ({C.num(start)} at the start)" if start is not None else C.count(target, row)
    own = f"{did} step(s) of the ruler's own taken by the game"
    if not did:
        own = "nothing of the ruler's own was taken by the game" + (": what came is the everyday rules' work" if b and b.get("result") == "met" else "")
    if steps["refused_n"]:
        why, k = next(iter(steps["refused"].items()))
        own += f"; {steps['refused_n']} refused ({k} times {why})"
    return [f"- {name}, {when}: {kept}", f"    promised {said}; measured {C.num(got)}; {own}."]


def _decrees(log: list[dict], rows: list[dict], book: dict) -> list[str]:
    held = {str(d.get("id")): d for d in book.get("decrees") or [] if isinstance(d, dict)}
    # (0.110 2.8) by the report that showed it (the log's own "decree" lines), not by the game's yes alone. An id comes
    # again (a second name, more slabs): each council's order has the first word after it
    said = [r for r in log if r.get("event") == "decree"]
    words_of = {"seen": "carried out", "lost": "NOT CARRIED OUT: the game said yes twice, the fort never showed it",
                "refused": "REFUSED by the game", "unread": "the game said yes; no report can show whether it was done"}
    acts = [r for r in rows if r.get("kind") == "decision" and r.get("rule") == "ruler" and (r.get("result") or {}).get("ok") is True]
    out = []
    for r in log:
        if r.get("event") != "council":
            continue
        for words, (ident, what) in zip(r.get("orders") or [], r.get("decrees") or []):
            tail = str(ident).partition(":")[2]
            end = next((x for x in said if str(x.get("id")) == str(ident) and x.get("what") in (what, None)
                        and (_tick(x) or 0) >= (_tick(r) or 0)), None)
            mine = held.get(str(ident)) or {}
            if end is not None:
                came = words_of.get(str(end.get("result")), "NOT CARRIED OUT") + (f": {end['why']}" if end.get("why") else "")
            elif mine.get("what") == what and mine.get("seen") is not None:
                came = "carried out"
            else:
                came = ""
            took = any(tail in {str(v) for v in r2["action"].values()} and (_tick(r2) or 0) >= (_tick(r) or 0) for r2 in acts)
            out.append(f"- {words} ({_when_words(r)}): " + (came or (
                "the game said yes, the fort does not show it yet" if took else "not seen carried out")))
    return out


def _failed(rows: list[dict], inside) -> list[str]:
    """The survival and defence steps the game refused while a lease was open and never took later in it."""
    from types import SimpleNamespace

    from hold_classes import EXPANSION, step_class
    bad, fine, calm = {}, {}, set()
    for i, r in enumerate(rows):
        a, res = r.get("action"), r.get("result")
        if r.get("kind") != "decision" or r.get("mode") == "dry-run" or not isinstance(a, dict) or not isinstance(res, dict) \
                or step_class(SimpleNamespace(rule=r.get("rule"), action=a)) == EXPANSION:
            continue
        k = (str(r.get("rule")), str(a.get("type")))
        if res.get("ok") is True:
            fine[k] = i
        elif not inside(r):
            calm.add(k)
        else:
            bad.setdefault(k, []).append((i, str(res.get("error") or res.get("refused") or "refused")[:110]))
    stay = {k: v for k, v in bad.items() if fine.get(k, -1) < v[-1][0]}
    out = []
    for (rule, kind), v in sorted(stay.items(), key=lambda x: -len(x[1]))[:6]:
        out.append(f"- {rule}{'' if rule == kind else f' ({kind})'}, {len(v)} time(s): {v[-1][1]}"
                   + (" [refused without a lease too]" if (rule, kind) in calm else ""))
    if len(stay) > 6:
        out.append(f"- and {len(stay) - 6} more")
    return out


def _supplies(folder: Path, spans: list) -> str:
    """The lowest drink and food while a lease was open (timeline.csv, a row a game day)."""
    import csv
    got = {"drink_pd": [], "meals_pd": [], "hungry": []}
    try:
        with (folder / "timeline.csv").open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                try:
                    if any(a // DAY <= int(r["day"]) <= b // DAY for _, _, a, b in spans):
                        for k in got:
                            got[k].append(float(r[k]))
                except (KeyError, TypeError, ValueError):
                    continue
    except OSError:
        return ""
    if not all(got.values()):
        return ""
    return (f"Lowest while a lease was open: {min(got['drink_pd']):g} drinks and {min(got['meals_pd']):g} meals a head; "
            f"at most {max(got['hungry']):g} hungry.")


def after(logs: Path, hours: float = 24) -> list[str]:
    import death_ledger
    import ruler_card
    import ruler_page
    import scenario_ruler
    from perf import read_rows
    from tokens import PC_CAP_DEFAULT
    logs = Path(logs)
    folders = [p for p in (logs / "forts").glob("*") if (p / "journal.jsonl").is_file()]
    if not folders:
        return [f"No fort's journal under {logs}: is this a fort's logs folder, or a bench run's?"]
    folder = max(folders, key=lambda p: ((p / "ruler-log.jsonl").is_file(), (p / "journal.jsonl").stat().st_mtime))
    whole = log = read_rows(folder / "ruler-log.jsonl")
    old = sorted(folder.glob("journal.*.jsonl"), key=lambda p: -int(p.name.split(".")[1]) if p.name.split(".")[1].isdigit() else 0)
    rows = [r for p in [*old, folder / "journal.jsonl"] for r in read_rows(p)]
    times = [t for t in map(_time, rows + log) if t]        # (the ruler's lines come a moment before the cycle's journal)
    if not times:
        return [f"The journal of {folder.name} holds no line with a time."]
    end = max(times)
    start = max(min(times), end - timedelta(hours=hours))

    def recent(r):
        return (t := _time(r)) is not None and start <= t <= end + timedelta(minutes=5)
    every, log = leases(log, rows), [r for r in log if recent(r)]
    rows_now = [r for r in rows if recent(r)]
    mine = [x for x in every if recent(x["close"] or x["open"]) or not x["close"] and not x.get("undone")]
    card = _json(logs / ruler_card.FILE)[0] or {}
    bench = _json(logs / scenario_ruler.CONFIG_FILE)[0]
    cfg = {**(_json(logs.parent / "config.json")[0] or {}), **((bench or {}).get("config") or {})}
    live = card.get("mode") == "live" or any(r.get("event") in ("answer", "no_answer") for r in log)
    where = [logs / "ruler"] if bench is not None and cfg.get("ruler_dir") else [purse_dir(cfg, logs.parent)]
    book = purse(where[0])

    out = [f"The ruler's night: {folder.name}, {start:%d %b %H:%M} to {end:%d %b %H:%M}"
           + (f"; mode: {ruler_card.MODES.get(card.get('mode'), card.get('mode'))}" if card.get("mode") else "")]
    if not log and not every:
        out += ["The ruler wrote nothing in this fort: it was off, or its keeper was not started again after the change."]
    ended = [x["close"]["row"] for x in mine if x["close"] and not x.get("undone")]
    kept = [r for r in ended if r.get("result") == "met"]
    own = sum(bool(r.get("did")) for r in kept)
    out += ["", f"IN SHORT: {len(ended)} promise(s) ended, {len(kept)} kept ({own} by its own work, {len(kept) - own} by the everyday "
            f"rules), {sum(r.get('result') == 'part' for r in ended)} kept in part; {sum(not x['close'] and not x.get('undone') for x in mine)} open."]
    short = len(out)
    days = {(start.date() + timedelta(days=i)).isoformat() for i in range((end.date() - start.date()).days + 1)}
    answered = sum(r["tokens"] for r in log if r.get("event") == "answer" and type(r.get("tokens")) is int)
    share = cfg.get("ruler_day_share")
    out += ["", "THE CALLS"] + _calls(log, live, card) \
        + _tokens(book, answered, days, live, share if type(share) in (int, float) and 0 <= share <= 1 else SHARE, whole)
    if live and cfg.get("pc_token_cap", PC_CAP_DEFAULT) != CAP:
        out.append(f"(config.json's pc_token_cap: {cfg.get('pc_token_cap', 'none, so ' + format(PC_CAP_DEFAULT, ','))}; advised {CAP:,}.)")

    if any(r.get("event") in ("answer", "no_answer") for r in log):              # (0.112) ruler_page
        quiet = ruler_page.silence(log)
        out += [quiet] if quiet else []
        out += ["", "ITS COUNCILS"] + (ruler_page.councils(log) or ["None was answered with something to do."])
        out += ["", "WHAT WAS REFUSED OF ITS ANSWERS"] + ruler_page.refused(log)
    out += ["", "THE LEASES"]
    spans, sent, refused = [], 0, 0
    for x in mine:
        a, b = x["open"], x["close"]
        # by the PC's clock and by the game's: after an older save was loaded one of them alone would lie
        spans.append((_time(a) if a else start, _time(b or x.get("undone") or {}) or end, _tick(a) if a else 0, _tick(b) if b else 1 << 60))
        steps = scenario_ruler.steps([r for r in rows if _in(r, spans[-1:]) and (r.get("action") or {}).get("type") not in DECREES])
        sent, refused = sent + sum(steps["sent"].values()), refused + steps["refused_n"]
        out += _lease_lines(x, card, steps)
    out += [] if mine else ["None was opened."]
    out += ruler_page.works(ended)
    if refused and not sent:
        out.insert(short, f"NOTHING IT CHOSE WAS EVER BEGUN: the game refused all {refused} steps (why: under the leases). Not another night so.")
    out += ["", "THE SIGNS THAT STOP A WORK"] + _stops(ended, log)
    memory = _json(folder / "memory.json")[0] or {}
    try:
        data = json.loads(memory["kinds"]["working"])["data"]
    except (KeyError, TypeError, ValueError):
        data = {}
    ruler = (data.get("ext") or {}).get("ruler")
    out += ["", "THE DECREES"] + (_decrees(log, rows_now, ruler if isinstance(ruler, dict) else {}) or ["None."])

    def inside(r):
        return _in(r, spans)
    dead = death_ledger.deaths(rows, start, end)
    out += ["", f"THE DEAD: {len(dead) or 'none'}"]
    for d in dead[:8]:
        d["row"] = {"time": d["time"].isoformat(), "event": d["event"]}
        ev = d["event"]
        cause = str(ev.get("cause") or "no cause given").lower().replace("_", " ")
        out.append(f"- {ev.get('name') or '?'}: {d['class'].replace('_', ' ')}, {cause}"
                   + (f", by {ev['killer']}" if ev.get("killer") else "") + (" (a lease was open)" if inside(d["row"]) else " (no lease open)"))
    if len(dead) > 8:
        out.append(f"- and {len(dead) - 8} more")
    out += ["", "SURVIVAL AND DEFENCE RULES WHILE A LEASE WAS OPEN"]
    fails = [f"- {k} stopped with an error {v.get('n')} cycle(s) in a row: {v.get('why')}"
             for k, v in (data.get("guard_fails") or {}).items() if isinstance(v, dict)]
    failed = fails + _failed(rows_now, inside) if spans else []
    out += failed or ["None failed for good."]
    if live:
        over = any(d["used"] > book["ceiling"] for k, d in book["days"].items() if k in days) if book else False
        over = over or cfg.get("ruler_hard_cap_on", True) is True and most_in(book, _window_hours(cfg), start.timestamp()) > (book or {}).get("ceiling", 0)
        n = sum(not x.startswith("- and ") for x in failed)
        out[short:short] = ["", "WHAT THE FIRST LIVE NIGHT WAS TO SHOW"] + _wanted(log, ended, n, over)
    out += [x for x in [_supplies(folder, spans)] if x]
    out.append("(A refused step is the game's no, asked for and not taken later. It does not say the ruler caused it.)")
    return out


def wrote(logs: Path, hours: float, now: float | None = None) -> bool:
    """Has a ruler of this fort written anything in the last hours?"""
    now = time.time() if now is None else now
    for p in (logs / "forts").glob("*/ruler-log.jsonl"):
        try:
            if now - p.stat().st_mtime < hours * 3600:
                return True
        except OSError:
            continue
    return False


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    p = argparse.ArgumentParser(description="The ruler's live night: before and after. No model call, no tokens.")
    p.add_argument("what", nargs="?", choices=("before", "after"), help="left out: the last night's page if there is one, then the check")
    p.add_argument("--fort", default=str(Path(__file__).resolve().parent.parent), help="the fort's folder (default: this one)")
    p.add_argument("--hours", type=float, help="before: how long the night is (9); after: how far back to look (24)")
    p.add_argument("--want", default="", help="before: the version every folder must have")
    p.add_argument("--logs", help="after: a logs folder, or a bench run's (default: the fort's)")
    a = p.parse_args(argv)
    root = Path(a.fort).resolve()
    if a.what is None:
        if wrote(root / "logs", 24):
            print("\n".join([*after(root / "logs", 24), "", "=" * 60, ""]))
        go, lines = before(root, 9 if a.hours is None else a.hours, a.want)
        print("\n".join(lines))
        return 0 if go else 1
    if a.what == "before":
        go, lines = before(root, 9 if a.hours is None else a.hours, a.want)
        print("\n".join(lines))
        return 0 if go else 1
    print("\n".join(after(Path(a.logs) if a.logs else root / "logs", 24 if a.hours is None else a.hours)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
