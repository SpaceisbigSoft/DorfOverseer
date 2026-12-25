"""The scenario bench's ruler set (0.109): the token AI as the fort's ruler, tried on a copied save.

    ruler_off       nothing staged, 200 days without a ruler: the other half of each pair
    ruler_frozen    (0.112) the same days by a live run's own founding, with no council after it (no call, no tokens)
    ruler_scripted  the same days with the free chooser (no call, no tokens)
    ruler_hang      `live` with a made-up model that never answers: the cycles must not wait for it
    ruler_dry       (0.111) `live` with a made-up model that answers from the page sent, and wrongly in every known way,
                    until the night's cap is reached (brain/ruler_dry.py): everything of the first live night but the call
    ruler_live      the real model on the subscription; only with --spend-tokens

How a run gets its ruler_mode: the bench never writes the slot's config.json. It writes
<run's logs>/bench-config.json (Slot.start_ai), and the overseer it starts (scenario_bench._overseer)
lays those keys over what dfhack.read_config() reads, in its own process only (install). There is
nothing to put back: a crash, a kill or a power cut leaves config.json as you wrote it. The purse and
the spotlight's file are the run's own too; ruler_live alone uses the PC's real purse, so that the
day's cap holds, but still its own spotlight file. A scenario that is not about the ruler runs with it
off when config.json says "live": a bench run spends no tokens unasked.

What a run is judged by: logs/ruler.json, forts/<fort>/ruler-log.jsonl, the journal, and
ruler-watch.jsonl, one line a cycle written beside them by install(): how long the ruler held the cycle,
whether a call was out, the open building projects with the tiles they dug. This file imports nothing
of the overseer's at its top (scenario_defs loads it).
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import scenario_rules as SR

DAY, YEAR = 1200, 403200
CONFIG_FILE = "bench-config.json"
WATCH = "ruler-watch.jsonl"
HANGS = "ruler-hangs.jsonl"
SPENDS = ("ruler_live",)              # never without --spend-tokens
OFF = "ruler_off"

_FORT = {"errors_max": 0, "neglect_max": 0, "floor": {"drink": 2, "food": 2}, "to_end": ("pass", "fail")}
SCENARIOS: dict[str, dict] = {
    OFF: {
        "about": "nothing staged, no ruler, 200 days: the half to set the other ruler scenarios against "
                 "(compare ruler_off.json ruler_scripted.json)",
        "stage": None, "when": {"day": 0}, "days": 200, "ruler": {"ruler_mode": "off"},
        "rule": {"kind": "ruler", "mode": "off", **_FORT}},
    "ruler_scripted": {
        "about": "the free ruler for 200 days: a lease opened, its steps taken by the game, its dig not slowing the "
                 "fort's own, a promise met or half met, nobody dead of neglect",
        "stage": None, "when": {"day": 0}, "days": 200, "ruler": {"ruler_mode": "scripted", "ruler_on": True, "ruler_charter": "The Maker"},      # (halls that end within the days: SLOW)
        "rule": {"kind": "ruler", "mode": "scripted", **_FORT}},
    "ruler_frozen": {
        "about": "(0.112, 10.3) the plan of a live run's founding, step by step, 200 days, no call and no tokens: that charter is "
                 "given in DFAI_RULER_CHARTER (tools/ruler_pairs.py charter); without one the run is void",
        "stage": None, "when": {"day": 0}, "days": 200, "ruler": {"ruler_mode": "frozen", "ruler_on": True},
        "rule": {"kind": "ruler", "mode": "frozen", **_FORT}},
    "ruler_hang": {
        "about": "a made-up model that never answers, 60 days (no tokens): the cycles go on as fast as without a call",
        "stage": None, "when": {"day": 0}, "days": 60,
        "ruler": {"ruler_mode": "live", "ruler_on": True, "strategist_backend": "subscription"}, "hang": True,
        "rule": {"kind": "hang", "errors_max": 0}},
    "ruler_dry": {
        "about": "a dry first night, 120 days (no tokens): a made-up model answers well and in every wrong way, then the cap is "
                 "reached; each failure told, none carried out, no call after the cap, the fort unharmed",
        "stage": None, "when": {"day": 0}, "days": 120,
        "ruler": {"ruler_mode": "live", "ruler_on": True, "strategist_backend": "subscription", "pc_token_cap": 150_000,
                  "ruler_works_rows": 0, "ruler_council_days": 5}, "dry": True,
        "rule": {"kind": "dry", "mode": "live", **_FORT}},
    "ruler_live": {
        "about": "SPENDS SUBSCRIPTION TOKENS, only with --spend-tokens: the real model rules for 200 days (its founding "
                 "and about three councils), judged as ruler_scripted; the tokens are told",
        "stage": None, "when": {"day": 0}, "days": 200, "ruler": {"ruler_mode": "live", "ruler_on": True},
        "rule": {"kind": "ruler", "mode": "live", **_FORT}},
}

# SLOW: without a charter named here each run drew one from its own run id, and in one of four or five the first
# lease was bolts (250 days) or armour (350): no end within 200 days, a void after an hour. The Maker's plan begins
# with a workshop, a library and a tavern (49, 62 and 73 days as a rule).

# the judges' numbers
DIG_DAYS = 10           # days of the fort's own digging wanted on each side before its pace is compared
SLOWED = 0.5            # in one run (a fort's digs differ by themselves): only under half the pace is a fail
SHAFTS = ("well",)      # (0.109.5) dug one tile after another, the rest held till then
SHAFT_TILES = 10        # tiles a shaft would have moved by itself beside the ruler's dig, before its pace is judged
PAIR_SLOWED = 0.8       # against the pair
ROWS_MIN = 5            # cycles with a call out, and without, before their times are compared
HELD_MS = 50            # contract: nothing of the ruler's holds a cycle longer; here the middle one, over that without a call
STALL_S = 60            # a cycle this late (and twice the latest without a call) waited for something
GIVEN_UP = ("timeout", "the answer came too late")          # ruler_loop's own words
GAP_MORE = 1.5          # the middle time between two cycles, with a call out against without


def spends(name: str) -> bool:
    """(0.112: a frozen ruler without a charter given would ask the model for one)"""
    return name in SPENDS or name == "ruler_frozen" and not os.environ.get("DFAI_RULER_CHARTER")


# --- the settings of one run ----------------------------------------------------------------

def settings(sc: dict, rundir, slot_name: str, theirs: dict) -> dict:
    """What bench-config.json holds: {"config": keys laid over config.json's, "hang", "watch", "live"}.
    `theirs`: the slot's config.json."""
    rundir, own = Path(rundir), sc.get("ruler")
    if own is None:
        return {"config": {"ruler_mode": "off"} if theirs.get("ruler_mode") == "live" else {}}
    out, live = dict(own), own["ruler_mode"] == "live"
    if own["ruler_mode"] == "frozen":
        out["ruler_charter_given"] = given_charter()
    if live:
        out["ruler_spotlight"] = slot_name                         # councils from the first season on
    made_up = bool(sc.get("hang") or sc.get("dry"))
    if not live or made_up:
        out["ruler_dir"] = str((rundir / "ruler").resolve())       # its own purse: the PC's is never charged
        out["pc_token_file"] = str((rundir / "ruler" / "tokens-today.json").resolve())
    return {"config": out, "hang": bool(sc.get("hang")), "watch": True, "live": live and not made_up,
            **({"dry": True} if sc.get("dry") else {})}


def given_charter() -> dict:
    """(0.112) The charter a frozen run plays by. None at hand: no run, for a frozen ruler would ask the model for one."""
    path = os.environ.get("DFAI_RULER_CHARTER") or ""
    try:
        c = json.loads(Path(path).read_text(encoding="utf-8")) if path else None
    except (OSError, ValueError):
        c = None
    from ruler_charter import clean
    if not isinstance(c, dict) or not clean(c).get("plan"):
        raise ValueError("ruler_frozen needs a live run's charter: DFAI_RULER_CHARTER names " + (path or "no file")
                         + " (python tools/ruler_pairs.py charter)")
    return c


def write_settings(rundir, d: dict) -> None:
    from dfhack import write_atomic
    write_atomic(Path(rundir) / CONFIG_FILE, json.dumps(d, indent=1))


def read_settings(rundir) -> dict:
    """The run's settings; without them (torn, gone) the ruler is off: nothing is ever spent by accident."""
    try:
        d = json.loads((Path(rundir) / CONFIG_FILE).read_text(encoding="utf-8"))
        if isinstance(d["config"], dict):
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"config": {"ruler_mode": "off"}}


def install(rundir, bench: Path) -> dict:
    """In the bench's own overseer process, before anything of the overseer's is imported."""
    import dfhack
    d, real, rundir = read_settings(rundir), dfhack.read_config, Path(rundir)
    over = d["config"]

    def read_config(path=None):
        got = real(path)
        return {**got, **over} if path is None else got
    dfhack.read_config = read_config
    if d.get("hang") or d.get("live") or d.get("dry"):
        import ruler_ask
        if not hasattr(ruler_ask, "SHARED") or not hasattr(ruler_ask, "COMMAND"):
            raise RuntimeError("ruler_ask has no SHARED or COMMAND any more: the bench can't keep its calls apart")
        ruler_ask.SHARED = str((rundir / "ruler-forts.json").resolve())       # (a bench fort is no sister of the real ones)
        if d.get("dry"):
            import ruler_loop
            ruler_ask.COMMAND = [sys.executable, "-u", str(Path(__file__).resolve().with_name("ruler_dry.py")), str(rundir.resolve())]
            ruler_loop.AGAIN_OTHER_S = 60
            ruler_loop.AGAIN_S = {**ruler_loop.AGAIN_S, "daily budget": 60, "night budget": 60, "not signed in": 60}
            real_due = ruler_loop.council_due        # (a council whenever the days allow: a night's worth of calls in 120 days)
            ruler_loop.council_due = lambda book, mode, now, cfg, lit: real_due(book, mode, now, cfg, lit) or (
                mode == "live" and ruler_loop._since(book["turns"].get("council"), now) >= ruler_loop._days(cfg, "ruler_council_days"))
        if d.get("hang"):
            import ruler_loop
            ruler_ask.COMMAND = [sys.executable, "-u", str(bench), "_hang"]
            ruler_loop.AGAIN_OTHER_S = 60               # the next call sooner than after 20 minutes
    if d.get("watch"):
        watch(rundir / WATCH)
    return d


def hang(rundir) -> int:
    """The made-up model: says it was asked, then nothing, until it is killed."""
    if rundir:
        with (Path(rundir) / HANGS).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": round(time.time(), 1)}) + "\n")
    time.sleep(3600)
    return 1


def projects(s: dict) -> list[dict]:
    """The report's open building projects, each in a few words."""
    pr = s.get("projects") if isinstance(s, dict) else None
    out = []
    for p in SR._list(pr.get("open") if isinstance(pr, dict) else None)[:16]:
        if isinstance(p, dict) and type(p.get("id")) is int:
            dig = p["dig"] if isinstance(p.get("dig"), dict) else {}
            out.append({"id": p["id"], "kind": p.get("kind"), "phase": p.get("phase"), "ruler": p.get("ruler") is True,
                        "dug": dig.get("dug"), "total": dig.get("total")})
    return out


def watch(path: Path) -> None:
    """One line a cycle, written round the ruler's part of it (f_ruler calls ruler_loop.cycle by its name)."""
    import ruler_loop
    real = ruler_loop.cycle

    def cycle(s, memory, cfg):
        t = time.perf_counter()
        try:
            return real(s, memory, cfg)
        finally:
            ms = (time.perf_counter() - t) * 1000
            try:
                date = s.get("date") or {}
                row = {"at": round(time.time(), 2), "tick": date["year"] * YEAR + date["tick"], "ms": round(ms, 1),
                       "mode": ruler_loop.mode_of(cfg), "call": ruler_loop.LIVE.get("job") is not None, "open": projects(s)}
                if row["mode"] != "off":                 # (0.109.3) a lease in danger sends nothing: no refusal tells of it
                    from ruler_place import danger
                    row["danger"] = danger(s, memory) or None
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
            except Exception:  # noqa: BLE001  (a measure never stops the fort)
                pass
    ruler_loop.cycle = cycle


# --- what a run left behind --------------------------------------------------------------------

def _rows(path) -> list[dict]:
    from perf import read_rows
    return read_rows(Path(path))


def _mid(v: list):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def pace(rows: list[dict]) -> dict:
    """Tiles a day the fort's own projects dug, while the ruler's was being dug too ("with") and while it
    was not, over the days on which the fort had one to dig; the ruler's own beside them.
    (0.109.5) "levels" and "shafts" hold the same apart: a well's shaft gives its miner one tile at a time, a hall
    a hundred, and days with only a shaft open are no measure of days with a hall (the bench, 24 Dec)."""
    kinds = ("any", "levels", "shafts")
    days = {k: {"with": 0.0, "without": 0.0} for k in kinds}
    tiles = {k: {"with": 0, "without": 0} for k in kinds}
    own_days, own = 0.0, 0
    for a, b in zip(rows, rows[1:]):
        try:
            gone = (b["tick"] - a["tick"]) / DAY
            if not 0 < gone <= 3:
                continue                     # an older save, or days nobody saw
            after = {p["id"]: p for p in b["open"]}
            got, his, his_dig = {}, 0, False
            for p in a["open"]:
                if p["phase"] != "dig" or not p["total"] or p["dug"] >= p["total"]:
                    continue
                q, n = after.get(p["id"]), 0
                if q is not None:
                    now = q["dug"] if q["phase"] == "dig" else p["total"]      # (furnished since: all of it is dug)
                    n = max(0, now - p["dug"])
                if p["ruler"]:
                    his, his_dig = his + n, True
                else:
                    for k in ("any", "shafts" if p.get("kind") in SHAFTS else "levels"):
                        got[k] = got.get(k, 0) + n
        except (KeyError, TypeError):
            continue
        if his_dig:
            own_days, own = own_days + gone, own + his
        side = "with" if his_dig else "without"
        for k, n in got.items():
            days[k][side] += gone
            tiles[k][side] += n

    def per(n, d):
        return round(n / d, 1) if d else None

    def sides(k):
        d, t = days[k], tiles[k]
        return {"with": per(t["with"], d["with"]), "without": per(t["without"], d["without"]),
                "days_with": round(d["with"], 1), "days_without": round(d["without"], 1)}
    return {**sides("any"), "all": per(sum(tiles["any"].values()), sum(days["any"].values())),
            "ruler": per(own, own_days), "ruler_days": round(own_days, 1),
            **{k: {**sides(k), "tiles_with": tiles[k]["with"], "tiles_without": tiles[k]["without"]} for k in kinds[1:]}}


def held_back(rows: list[dict]) -> dict:
    """(0.109.3) The game days the ruler rested for danger, by its reason, the longest first."""
    days: Counter = Counter()
    for a, b in zip(rows, rows[1:]):
        try:
            gone = (b["tick"] - a["tick"]) / DAY
        except (KeyError, TypeError):
            continue
        if a.get("danger") and 0 < gone <= 3:
            days[str(a["danger"])[:100]] += gone
    return {k: round(v, 1) for k, v in days.most_common(5)}


def times(rows: list[dict]) -> dict:
    """The cycles with a call out and without: how long the ruler held them (ms), and the real seconds
    from one to the next."""
    held, gaps = {True: [], False: []}, {True: [], False: []}
    for a, b in zip([None, *rows], rows):
        try:
            out = b["call"] is True or (a is not None and a["call"] is True)
            held[out].append(float(b["ms"]))
            if a is not None and b["at"] >= a["at"]:
                gaps[a["call"] is True].append(b["at"] - a["at"])
        except (KeyError, TypeError, ValueError):
            continue
    return {name: {"cycles": len(held[k]), "held_ms": _mid(held[k]), "held_ms_max": max(held[k], default=None),
                   "gap_s": None if not gaps[k] else round(_mid(gaps[k]), 1),
                   "gap_s_max": None if not gaps[k] else round(max(gaps[k]), 1)}
            for name, k in (("call", True), ("none", False))}


def steps(journal: list[dict]) -> dict:
    """The ruler's actions in the journal, and the levels finished: its own and the fort's."""
    sent, refused, mine, done = Counter(), Counter(), set(), []
    for r in journal:
        a, res = r.get("action"), r.get("result")
        if r.get("kind") != "decision" or not isinstance(a, dict) or not isinstance(res, dict) \
                or a.get("dry_run") or res.get("dry_run"):
            continue
        ok, kind = res.get("ok") is True, str(a.get("type"))
        if r.get("rule") in ("ruler", "ruler_step"):
            if ok:
                sent[kind] += 1
            else:
                refused[f"{kind}: {str(res.get('error') or res.get('refused') or 'refused')[:100]}"] += 1
            pid = res.get("project_id") if kind == "start_project" else a.get("project_id")
            if ok and type(pid) is int and (kind != "start_project" or res.get("ruler") is True):
                mine.add(pid)
        if ok and kind == "finish_project":
            done.append(a.get("project_id"))
    return {"sent": dict(sent), "refused": dict(refused.most_common(5)), "refused_n": sum(refused.values()),
            "ruler_finished": len({i for i in done if i in mine}), "fort_finished": len({i for i in done if i not in mine})}


def read(rundir, journal: list[dict]) -> dict:
    """Everything the ruler's rules ask, from the run's own logs. A file that isn't there is None or 0 here,
    and the judge says so."""
    rundir = Path(rundir)
    try:
        card = json.loads((rundir / "ruler.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        card = None
    card = card if isinstance(card, dict) else {}
    log = [r for p in rundir.glob("forts/*/ruler-log.jsonl") for r in _rows(p)]
    seen = _rows(rundir / WATCH)

    def of(what):
        return [r for r in log if r.get("event") == what]

    def lease(r, k):
        return r[k] if isinstance(r.get(k), dict) else {}
    closed = [{k: x.get(k) for k in ("id", "row", "name", "from", "to", "got", "result", "why", "did")}
              for x in (lease(r, "row") for r in of("closed"))]
    tokens = [r.get("tokens") for r in of("answer")]
    spent: dict = {}
    for r in of("answer"):
        if type(r.get("tokens")) is int:
            spent[str(r.get("of"))] = spent.get(str(r.get("of")), 0) + r["tokens"]
    now = card.get("now") if isinstance(card.get("now"), dict) else None
    return {"modes": sorted({str(r.get("mode")) for r in seen}), "cycles": len(seen), "waiting": card.get("waiting") or None,
            "opened": [{k: lease(r, "lease").get(k) for k in ("id", "row", "name", "by", "start", "target")} for r in of("opened")],
            "closed": closed, "now": now and {k: now.get(k) for k in ("name", "start", "last", "target", "days_left", "did", "waits")},
            "founded": [r.get("by") for r in of("founded")], "councils": len(of("council")),
            "answers": len(tokens), "tokens": sum(spent.values()), "tokens_by": spent,
            "tokens_unread": sum(1 for t in tokens if type(t) is not int or t <= 0),
            "no_answer": dict(Counter(str(r.get("why")) for r in of("no_answer") + of("dropped"))),
            "dry": _dry_facts(rundir, log),
            "hangs": len(_rows(rundir / HANGS)), "steps": steps(journal), "danger": held_back(seen), "dig": pace(seen), "times": times(seen)}


def _dry_facts(rundir: Path, log: list[dict]) -> dict:
    """The made-up model's own list of calls beside the ruler's log and the purse."""
    from ruler_dry import CALLS_FILE
    from ruler_night import most_in, purse
    calls = _rows(rundir / CALLS_FILE)
    if not calls:
        return {}
    book = purse(rundir / "ruler") or {}
    out = [r for r in log if r.get("event") == "answer" and r.get("used") is False or r.get("event") in ("no_answer", "dropped")]
    held = [str(r.get("why")) for r in log if r.get("event") == "no_answer"]
    return {"cases": [str(c.get("case")) for c in calls], "told": len(out), "budget": sum(w in ("daily budget", "night budget") for w in held),
            "spent": most_in(book, 20), "ceiling": book.get("ceiling") or 0}


# --- the judges: (track, rule, final) -> None or (outcome, reasons) ----------------------------------

def results_words(ev: dict) -> str:
    n = Counter(str(r.get("result")) if r.get("result") != "met" or r.get("did") else "met by the everyday rules"
                for r in ev["closed"])
    return ", ".join(f"{v} {k}" for k, v in n.items()) or "none closed"


def works_met(ev: dict) -> int:
    return sum(r.get("result") == "met" and bool(r.get("did")) for r in ev["closed"])


def works_words(ev: dict, days: float) -> str:
    """(0.111) Against the plan's goal: two works finished in a season of a grown fort (told, not judged: one run is one run)."""
    n = works_met(ev)
    a_season = n * 84 / days if days else 0
    return f"{n} work(s) finished whole by its own steps, {a_season:.1f} a season (the goal: 2)"


def dig_words(d: dict) -> tuple[bool | None, str]:
    """(did the ruler's dig leave the fort's its pace, or None: not to be told; in words).
    (0.109.5) Like against like: the fort's levels against its levels, its shafts against its shafts; either
    under half its pace is a slowdown. A shaft moves a tile in weeks by itself: it is judged once SHAFT_TILES were due."""
    kept, words = None, []
    for k, name in (("levels", "levels"), ("shafts", "well shafts")):
        r = d[k]
        n, m, was, now = r["days_with"], r["days_without"], r["tiles_without"], r["tiles_with"]
        if not n and not m:
            continue
        said = f"{name} {now} tiles in {n:g} days beside the ruler's, {was} in {m:g} without"
        if min(n, m) < DIG_DAYS or not was or (k == "shafts" and was / m * n < SHAFT_TILES):
            words.append(said + " (too little to judge)")
            continue
        ok = now / n >= SLOWED * was / m
        kept = ok if kept is None else kept and ok
        words.append(said + f" ({now / n:.1f} and {was / m:.1f} a day)")
    if kept is None:
        return None, (f"whether its dig slowed the fort's can't be told from this run alone ({'; '.join(words) or 'the fort dug nothing'}): "
                      f"compare it with {OFF}")
    return kept, "the fort's own digs: " + "; ".join(words)


def danger_words(ev: dict) -> str:
    """Since 0.109.3 a lease waits while the game's side sees a danger, so no refused step names it any more."""
    d = ev.get("danger") or {}
    return f"; it rested {sum(d.values()):g} days for danger, most: {next(iter(d))} ({next(iter(d.values())):g})" if d else ""


def _ruler(tr, rule, final):
    if not final:
        return None
    ev, mode = getattr(tr.more, "ruler", None), rule["mode"]
    if not ev or not ev["cycles"]:
        return "void", [f"the run left no {WATCH}: what the ruler did is not known"]
    if ev["modes"] != [mode]:
        return "void", [f"the ruler did not run as {mode}: {', '.join(ev['modes'])}"]
    fort = SR._grow(tr, rule, final)
    if fort[0] != "pass":
        return fort
    sent = sum(ev["steps"]["sent"].values())
    if mode == "off":
        if ev["opened"] or sent:
            return "fail", ["the ruler acted while it was off"]
        return fort
    if mode == "live" and not ev["answers"]:
        return "void", ["no answer of the model came: " + (", ".join(ev["no_answer"]) or ev["waiting"] or "it was never asked")]
    if not ev["opened"]:
        if tr.others:
            return "void", ["no lease was opened, but a danger of the game's own came: "
                            + ", ".join(map(str, list(tr.others.values())[:3]))]
        return "fail", [f"no lease was opened in {tr.day():.0f} days" + (f" ({ev['waiting']})" if ev["waiting"] else "") + danger_words(ev)]
    if not sent:
        return "fail", [f"{len(ev['opened'])} lease(s) opened, but no step of theirs was taken by the game"
                        + (f" ({ev['steps']['refused_n']} refused, most: {next(iter(ev['steps']['refused']))})"
                           if ev["steps"]["refused_n"] else "") + danger_words(ev)]
    kept, dig = dig_words(ev["dig"])
    if kept is False:
        return "fail", [f"the ruler's dig slowed the fort's: {dig}"]
    done = {r["result"] for r in ev["closed"] if r["result"] != "met" or r["did"]}
    words = [f"{len(ev['opened'])} lease(s) opened, {sent} step(s) taken by the game; {results_words(ev)}", dig, works_words(ev, tr.day())]
    if ev["answers"]:
        words.append(tokens_words(ev))
    if done & {"met", "part"}:
        return "pass", words + fort[1]
    if done & {"missed", "stopped"}:
        return "fail", ["no promise was kept, not even in part"] + words
    n = ev["now"]
    words[0] += danger_words(ev)
    return "void", ["no lease came to its own end" + (f": {n['name']} at {n['last']} of {n['target']}, {n['days_left']} days left"
                                                    if n else "")] + words


def tokens_words(ev: dict) -> str:
    return (f"{ev['tokens']:,} tokens in {ev['answers']} answer(s) ("
            + ", ".join(f"{k} {v:,}" for k, v in ev["tokens_by"].items()) + ")"
            + (f"; {ev['tokens_unread']} answer(s) without a count" if ev["tokens_unread"] else "")
            + (f"; no answer {sum(ev['no_answer'].values())} time(s): {', '.join(ev['no_answer'])}" if ev["no_answer"] else ""))


def _hang(tr, rule, final):
    if not final:
        return None
    ev = getattr(tr.more, "ruler", None)
    if not ev or not ev["cycles"]:
        return "void", [f"the run left no {WATCH}: the cycles were not timed"]
    if not ev["hangs"]:
        return "void", ["the made-up model was never asked: nothing was tested ("
                        + (", ".join(ev["no_answer"]) or ev["waiting"] or "no reason told") + ")"]
    if ev["answers"]:
        return "fail", ["an answer came from a model that gives none"]
    on, off = ev["times"]["call"], ev["times"]["none"]
    if min(on["cycles"], off["cycles"]) < ROWS_MIN or on["gap_s"] is None or off["gap_s"] is None:
        # few cycles with a call out may be the very fault: the one that waited it out
        if on["gap_s_max"] is None or on["gap_s_max"] < STALL_S:
            return "void", [f"too few cycles to compare: {on['cycles']} with a call out, {off['cycles']} without"]
    words = (f"with a call out / without: {on['held_ms']} / {off['held_ms']} ms held by the ruler, "
             f"{on['gap_s']} / {off['gap_s']} s from cycle to cycle, the longest {on['gap_s_max']} / {off['gap_s_max']} s")
    if on["gap_s_max"] >= max(STALL_S, 2 * (off["gap_s_max"] or 0)):
        return "fail", [f"a cycle waited while a call was out: {words}"]
    if on["held_ms"] > HELD_MS + (off["held_ms"] or 0) or (on["held_ms_max"] or 0) >= 5000:
        return "fail", [f"the ruler held the cycles up: {words}"]
    if on["gap_s"] > GAP_MORE * off["gap_s"] + 1:
        return "fail", [f"the cycles came slower: {words}"]
    # (by its own limit, 180 s, or as too old for the fort: 20 game days, sooner in a fast game)
    ended = sum(ev["no_answer"].get(k, 0) for k in GIVEN_UP)
    if not ended:
        return "fail", [f"the call that hung was never given up ({', '.join(ev['no_answer']) or 'no word of it'}): {words}"]
    return "pass", [f"{ev['hangs']} call(s) hung, {ended} given up; {words}"]


def _dry(tr, rule, final):
    if not final:
        return None
    ev = getattr(tr.more, "ruler", None)
    if not ev or not ev["cycles"]:
        return "void", [f"the run left no {WATCH}: what the ruler did is not known"]
    d = ev.get("dry") or {}
    if not d:
        return "void", ["the made-up model was never asked (" + (", ".join(ev["no_answer"]) or ev["waiting"] or "no reason told") + ")"]
    from ruler_dry import SCRIPT
    bad = [c for c in d["cases"] if c not in ("good", "fenced", "talk", "taboo")]        # (taboo: the rest of that council holds)
    words = [f"{len(d['cases'])} call(s) to the made-up model, {len(bad)} of them bad, {d['told']} failure(s) told; "
             f"{d['spent']:,} of {d['ceiling']:,} made-up tokens; {len(ev['opened'])} lease(s) opened, {results_words(ev)}"]
    if d["spent"] > d["ceiling"]:
        return "fail", ["the cap did not hold"] + words
    if d["told"] < len(bad):
        return "fail", ["a failure of the model's was not told"] + words
    fort = SR._grow(tr, rule, final)
    if fort[0] != "pass":
        return fort[0], fort[1] + words
    if not ev["opened"]:
        return "fail", ["no answer of the good ones ever began a work"] + words
    missed = [c for c in SCRIPT if c not in d["cases"]]
    if missed:
        return "void", [f"too few councils: never tried {', '.join(missed)}"] + words
    if not d["budget"]:
        return "void", ["the cap was never reached"] + words
    return "pass", words + fort[1]


KINDS = {"ruler": _ruler, "hang": _hang, "dry": _dry}


# --- in numbers, and the pair ---------------------------------------------------------------------------

# (key, words, which way is better), after scenario_health.ROWS, for a ruler scenario's result only
ROWS = [
    ("fort_finished", "levels the fort's own rules finished", 1), ("ruler_finished", "  the ruler's", 1),
    ("dig_day", "tiles a day the fort's own digs moved", 1), ("dig_with", "  its levels (no well shafts) beside the ruler's dig", 1),
    ("dig_without", "  without it", 0), ("ruler_dig_day", "  the ruler's own dig", 0),
    ("leases", "the ruler's leases", 0), ("lease_results", "  how they ended", 0),
    ("works_met", "  finished whole by its own steps", 1),
    ("ruler_steps", "its steps the game took", 0), ("ruler_refused", "  refused", -1),
    ("ruler_ms", "ms the ruler held a cycle (middle)", -1), ("ruler_ms_max", "  the longest", -1),
    ("tokens", "tokens its answers cost", -1), ("answers", "  in answers", 0),
]


def numbers(ev: dict) -> dict:
    t, d, s = ev["times"], ev["dig"], ev["steps"]
    longest = [x for x in (t["call"]["held_ms_max"], t["none"]["held_ms_max"]) if x is not None]
    more = max(("call", "none"), key=lambda k: t[k]["cycles"])
    return {"fort_finished": s["fort_finished"], "ruler_finished": s["ruler_finished"], "dig_day": d["all"], "dig_with": d["levels"]["with"],
            "dig_without": d["levels"]["without"], "ruler_dig_day": d["ruler"], "leases": len(ev["opened"]),
            "lease_results": dict(Counter(str(r["result"]) for r in ev["closed"])), "works_met": works_met(ev), "ruler_steps": sum(s["sent"].values()),
            "ruler_refused": s["refused_n"], "ruler_ms": t[more]["held_ms"], "ruler_ms_max": max(longest, default=None),
            "tokens": ev["tokens"], "answers": ev["answers"]}


# what a pair may not lose: (key, words, the most it may be worse, as a share of the other's or in the number's own unit)
KEEP = [("deaths", "citizens dead", "more", 0), ("drink_per_head", "drink a head", "share", 0.8), ("drink_low", "lowest drink a head", "share", 0.8),
        ("food_per_head", "food a head", "share", 0.8), ("food_low", "lowest food a head", "share", 0.8),
        ("pop", "citizens", "share", 0.9), ("soldiers_armed", "armed soldiers", "share", 0.8), ("unhappy_pct", "unhappy, %", "more", 5),
        ("fort_finished", "levels the fort's own rules finished", "share", 0.8), ("dig_day", "tiles a day of the fort's own digs", "share", PAIR_SLOWED),
        ("errors", "errors", "more", 0)]


def is_pair(a: dict, b: dict) -> bool:
    x, y = a.get("scenario"), b.get("scenario")
    return x in SCENARIOS and y in SCENARIOS and OFF in (x, y) and x != y


def pair(a: dict, b: dict) -> dict | None:
    """A run with the ruler against its run without: {"verdict": "nothing lost" | "lost" | "not known",
    "lost", "unread", "lines"}; None when the two are no pair."""
    if not is_pair(a, b):
        return None
    off, on = (a, b) if a["scenario"] == OFF else (b, a)
    x, y, lost, unread = off.get("health") or {}, on.get("health") or {}, [], []
    for key, words, how, most in KEEP:
        p, q = x.get(key), y.get(key)
        if type(p) not in (int, float) or type(q) not in (int, float):
            unread.append(words)
        elif (q - p > most) if how == "more" else (q < p * most):
            lost.append(f"{words}: {p:g} without the ruler, {q:g} with it")
    ev = on.get("ruler") or {}
    lines = [f"The ruler ({on['scenario']}): " + (f"{len(ev['opened'])} lease(s), {results_words(ev)}; "
                                                f"{sum(ev['steps']['sent'].values())} step(s) taken by the game" if ev else "no record of it")]
    if ev.get("answers"):
        lines.append(tokens_words(ev))
    unfair = [r for r in (off, on) if r.get("outcome") == "void"] or off.get("source_md5") != on.get("source_md5") \
        or not off.get("source_md5") or abs((off.get("played_days") or 0) - (on.get("played_days") or 0)) > 1
    verdict = "not known" if unfair or (unread and not lost) else "lost" if lost else "nothing lost"
    lines += [f"Lost with it: {w}" for w in lost]
    if unread:
        lines.append("Not read in both: " + ", ".join(unread))
    lines.append({"nothing lost": "The pair: nothing lost with the ruler", "lost": f"The pair: {len(lost)} thing(s) worse with the ruler",
                  "not known": "The pair gives no answer" + (" (see the notes)" if unfair else "")}[verdict])
    return {"verdict": verdict, "lost": lost, "unread": unread, "lines": lines}
