"""A bench run in numbers (0.107.1): how the fort did, how the AI worked, and two
runs side by side. From the full report before and after the run, the run's own
logs (journal, perf.jsonl, timeline.csv) and the bench's facts. What couldn't be
read is None and shown as "-", never 0.

    python brain\\scenario_bench.py compare "D:\\results\\old\\1-grow.json" "D:\\results\\new\\1-grow.json"
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import scenario_ruler
from util import as_dict as _d, as_list as _l

STUCK_DAYS = 14          # planner_config order_stuck_days: an order that hasn't moved this long
REPEAT_MIN = 5           # the same request answered "nothing changed", or refused, this often
FOOD = ("prepared_meals", "meat", "fish", "cheese", "plants")      # (the facts' `food`, lua/ai-feat-scenario.lua)

# (key, words, which way is better: 1 more, -1 less, 0 only told)
ROWS = [
    ("pop", "citizens at the end", 1), ("pop_change", "  more than at the start", 1),
    ("deaths", "citizens dead", -1), ("deaths_by_cause", "  by cause", 0),
    ("drink_per_head", "drink a head", 1), ("drink_low", "  lowest", 1),
    ("food_per_head", "food a head", 1), ("food_low", "  lowest", 1),
    ("idle_pct", "truly idle, %", -1), ("unhappy_pct", "unhappy, %", -1),
    ("rooms_finished", "rooms and levels finished in the run", 1), ("rooms_open", "  still open", 0),
    ("buildings", "buildings and furniture at the end", 1), ("buildings_change", "  more than at the start", 1),
    ("wealth_change", "wealth made", 1),
    ("squads", "squads", 1), ("squads_armed", "  with a weapon in every hand", 1),
    ("soldiers", "soldiers", 1), ("soldiers_armed", "  armed", 1),
    ("orders", "work orders at the end", 0), ("orders_stuck", f"  not moved for {STUCK_DAYS} days", -1),
    ("actions", "actions done", 0), ("repeats", f"requests without effect {REPEAT_MIN}+ times", -1),
    ("refused", "actions refused", -1),
    ("ai_s_cycle", "AI seconds a cycle (middle)", -1), ("ai_s_cycle_high", "  9 in 10 under", -1),
    ("ai_ms_day", "AI ms a game day (middle)", -1), ("tps", "game ticks a second (middle)", 1),
    ("errors", "errors logged", -1), ("cycles", "cycles", 0), ("minutes", "real minutes", 0),
]


def _n(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _sum(d) -> int | None:
    v = [x for x in _d(d).values() if _n(x) is not None]
    return sum(v) if v else None


def _less(a, b):
    return None if a is None or b is None else round(a - b, 2)


def _mid(v: list, part: float = 0.5):
    v = sorted(x for x in v if _n(x) is not None)
    return v[min(len(v) - 1, int(len(v) * part))] if v else None


def _in_hand(p: dict) -> int | None:
    n = _n(p.get("in_hand"))
    return _n(p.get("armed")) if n is None else n


def of_state(s: dict | None) -> dict:
    """The numbers of one full report ({} for none)."""
    s = _d(s)
    if not s:
        return {}
    dw, st, b, mil, pr = (_d(s.get(k)) for k in ("dwarves", "stocks", "buildings", "military", "projects"))
    pop, out = _n(dw.get("total")), {}
    out["pop"] = pop
    if pop:
        out["drink_per_head"] = round(st["drink"] / pop, 2) if _n(st.get("drink")) is not None else None
        eat = [st[k] for k in FOOD if _n(st.get(k)) is not None]
        out["food_per_head"] = round(sum(eat) / pop, 2) if eat else None
        stress = _d(dw.get("stress"))
        if stress:
            out["unhappy_pct"] = round(100 * sum(_n(stress.get(k)) or 0 for k in ("miserable", "very_unhappy", "unhappy")) / pop, 1)
    try:
        from outcomes import idle_free_pct
        out["idle_pct"] = idle_free_pct(dw)
    except Exception:  # noqa: BLE001
        out["idle_pct"] = None
    out["rooms_done"], out["rooms_open"] = _n(pr.get("done_total")), len(pr["open"]) if isinstance(pr.get("open"), list) else None
    parts = [n for n in (_sum(b.get(k)) for k in ("workshops", "furnaces", "other")) if n is not None]
    out["buildings"] = sum(parts) if parts else None
    out["wealth"] = _n(s.get("wealth")) if not isinstance(s.get("wealth"), dict) else _n(s["wealth"].get("total"))
    if isinstance(mil.get("squads"), list) or mil.get("squads") == {}:
        sq = [q for q in _l(mil.get("squads")) if isinstance(q, dict)]
        out["squads"] = len(sq)
        # (in hand: `armed` counts a weapon only given too, one shut outside the gate: "1 squad with a weapon
        # in every hand" beside "0 soldiers armed", goblins of 23 Dec)
        out["squads_armed"] = sum(1 for q in sq if (_n(q.get("members")) or 0) > 0
                                  and (_in_hand(_d(q.get("power"))) or 0) >= q["members"])
    gear = _d(mil.get("gear"))
    out["soldiers"], out["soldiers_armed"] = _n(gear.get("soldiers")), _n(_d(gear.get("held")).get("armed"))
    if out["soldiers_armed"] is None:                 # (an older bridge: the squads on duty alone)
        out["soldiers_armed"] = _n(gear.get("armed"))
    out["orders"] = len(s["orders"]) if isinstance(s.get("orders"), list) else None
    stuck = _d(s.get("stuck")).get("list")
    if isinstance(stuck, (list, dict)):
        out["orders_stuck"] = sum(1 for x in _l(stuck) if isinstance(x, dict) and x.get("kind") == "order"
                                  and (_n(x.get("still_days")) or 0) >= STUCK_DAYS)
    return out


def of_journal(rows: list[dict]) -> dict:
    """What the AI did, what was refused, and what it asked again and again for nothing."""
    from run_summary import _what
    try:
        from planner_upkeep import NO_CHANGE
    except ImportError:
        NO_CHANGE = {}
    done, refused, empty, why = 0, Counter(), Counter(), {}
    for r in rows:
        a, res = _d(r.get("action")), _d(r.get("result"))
        if r.get("kind") != "decision" or not a.get("type") or a.get("dry_run") or res.get("dry_run") or res.get("waiting"):
            continue
        key = f"{r.get('rule')}: {_what(a)}"
        if res.get("ok") is False:
            refused[key] += 1
            why[key] = str(res.get("error") or res.get("refused") or "refused")[:140]
            continue
        if res.get("ok") is not True:
            continue
        done += 1
        said = NO_CHANGE.get(a["type"])
        try:
            if said and said(a, res):
                empty[key] += 1
        except Exception:  # noqa: BLE001  (an answer of another shape says nothing)
            pass
    tried = refused + empty
    return {"actions": done, "refused": sum(refused.values()), "repeats": sum(1 for n in tried.values() if n >= REPEAT_MIN),
            "refused_top": [{"what": k, "n": n, "why": why[k]} for k, n in refused.most_common(8)],
            "repeats_top": [{"what": k, "n": n, "refused": refused[k]} for k, n in tried.most_common(8) if n >= REPEAT_MIN]}


def of_logs(rundir) -> dict:
    """perf.jsonl and timeline.csv of the run's folder."""
    out: dict = {}
    from perf import read_rows
    perf = [r for p in Path(rundir).glob("forts/*/perf.jsonl") for r in read_rows(p) if "ai_ms" in r]
    ms = _mid([r.get("ai_ms") for r in perf])
    high = _mid([r.get("ai_ms") for r in perf], 0.9)
    out["ai_s_cycle"] = None if ms is None else round(ms / 1000, 2)
    out["ai_s_cycle_high"] = None if high is None else round(high / 1000, 2)
    out["ai_ms_day"], out["tps"] = _mid([r.get("ms_per_day") for r in perf]), _mid([r.get("tps") for r in perf])
    idle, unhappy = [], []
    for p in Path(rundir).glob("forts/*/timeline.csv"):
        try:
            with p.open(encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    for k, to in (("idle_free_pct", idle), ("unhappy_pct", unhappy)):
                        try:
                            to.append(float(r[k]))
                        except (KeyError, TypeError, ValueError):
                            pass
        except OSError:
            continue
    # (over the run's days: one report catches the fort at one moment)
    if idle:
        out["idle_pct"] = round(sum(idle) / len(idle), 1)
    if unhappy:
        out["unhappy_pct"] = round(sum(unhappy) / len(unhappy), 1)
    return out


def gather(start: dict | None, end: dict | None, rundir, rows: list[dict], res: dict, facts=None) -> dict:
    """The run's numbers. `res`: the result so far (deaths, ai, minutes); `facts`: the
    track's own (scenario_rules.Facts), for the lowest stocks."""
    a, b = of_state(start), of_state(end)
    out = {k: b.get(k) for k in ("pop", "drink_per_head", "food_per_head", "idle_pct", "unhappy_pct", "rooms_open", "buildings",
                                 "squads", "squads_armed", "soldiers", "soldiers_armed", "orders", "orders_stuck")}
    out.update(pop_change=_less(b.get("pop"), a.get("pop")), rooms_finished=_less(b.get("rooms_done"), a.get("rooms_done")),
               buildings_change=_less(b.get("buildings"), a.get("buildings")), wealth_change=_less(b.get("wealth"), a.get("wealth")))
    if rundir:
        out.update({k: v for k, v in of_logs(rundir).items() if v is not None})
    out.update(of_journal(rows))
    ai = _d(res.get("ai"))
    out.update(deaths=len(_l(res.get("deaths"))),
               deaths_by_cause=dict(Counter(str(d.get("cause") or "unknown") for d in _l(res.get("deaths")))),
               errors=_n(ai.get("errors")), cycles=_n(ai.get("cycles")), minutes=_n(res.get("minutes")))
    if facts is not None:
        out["drink_low"], out["food_low"] = facts.low.get("drink"), facts.low.get("food")
        for k in ("drink", "food"):                    # (no report at the end: the bench's own last count)
            if out.get(f"{k}_per_head") is None:
                out[f"{k}_per_head"] = facts.now.get(k)
    return out


def _show(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, dict):
        return ", ".join(f"{k.lower()} {n}" for k, n in sorted(v.items())) or "none"
    return f"{v:g}" if isinstance(v, (int, float)) else str(v)


def all_rows(*hs: dict) -> list:
    """ROWS, and the ruler's own where a result has them (0.109)."""
    return ROWS + (scenario_ruler.ROWS if any("ruler_steps" in h for h in hs) else [])


def table(h: dict) -> str:
    rows = all_rows(h)
    w = max(len(t) for _, t, _ in rows)
    lines = [f"{t:{w}}  {_show(h.get(k))}" for k, t, _ in rows]
    for k, t in (("repeats_top", "asked again and again for nothing"), ("refused_top", "most refused")):
        if h.get(k):
            lines += ["", t + ":"] + [f"  {x['n']:>4}x {x['what']}" + (f" ({x['why']})" if x.get("why") else "") for x in h[k][:5]]
    return "\n".join(lines)


def _name(r: dict) -> str:
    who = f"{r['scenario']} " if r.get("scenario") in scenario_ruler.SCENARIOS else ""
    return f"{who}{r.get('bridge_version') or '?'} {r.get('outcome', '?')}"


def notes(a: dict, b: dict) -> list[str]:
    """Why two results may not be set against each other as they are."""
    out = []
    if a.get("scenario") != b.get("scenario") and not scenario_ruler.is_pair(a, b):
        out.append(f"two different scenarios: {a.get('scenario')} and {b.get('scenario')}")
    sa, sb = a.get("source_md5"), b.get("source_md5")
    if not sa or not sb:
        out.append("whether both began from the same save is not known")
    elif sa != sb:
        out.append("they did not begin from the same save: the differences may be the forts'")
    da, db = _n(a.get("played_days")), _n(b.get("played_days"))
    if da is None or db is None or abs(da - db) > 1:
        out.append(f"not the same length: {_show(da)} and {_show(db)} game days (sums can't be compared)")
    for who, r in (("A", a), ("B", b)):
        if r.get("outcome") == "void":
            out.append(f"{who} is void: {'; '.join(map(str, _l(r.get('reasons'))))[:200]}")
        if _d(r.get("health")).get("no_end_report"):
            out.append(f"{who} has no report of its end: most numbers are missing")
    out.append("one run each: the game rolls its own dice, a small difference says nothing")
    return out


def compare(a: dict, b: dict) -> dict:
    """{"rows": [{key, what, a, b, diff, better: "A" | "B" | ""}], "notes"}. B is the newer."""
    ha, hb, rows = _d(a.get("health")), _d(b.get("health")), []
    for k, t, way in all_rows(ha, hb):
        x, y = ha.get(k), hb.get(k)
        diff = _less(_n(y), _n(x))
        better = "" if not diff or not way else ("B" if diff * way > 0 else "A")
        rows.append({"key": k, "what": t, "a": x, "b": y, "diff": diff, "better": better})
    return {"a": _name(a), "b": _name(b), "rows": rows, "notes": notes(a, b),
            **({"pair": p} if (p := scenario_ruler.pair(a, b)) else {})}


def compare_text(c: dict) -> str:
    w = max(len(r["what"]) for r in c["rows"])
    cols = [(_show(r["a"]), _show(r["b"]), "" if r["diff"] is None else f"{r['diff']:+g}" if r["diff"] else "=") for r in c["rows"]]
    wa, wb = max(len(c["a"]), *(min(len(x[0]), 40) for x in cols)) + 2, max(len(c["b"]), *(min(len(x[1]), 40) for x in cols)) + 2
    lines = [f"{'':{w}}  {'A ' + c['a']:>{wa}}  {'B ' + c['b']:>{wb}}  {'B - A':>9}  better", "-" * (w + wa + wb + 21)]
    for r, (x, y, d) in zip(c["rows"], cols):
        lines.append(f"{r['what']:{w}}  {x:>{wa}}  {y:>{wb}}  {d:>9}  {r['better']}".rstrip())
    return "\n".join(lines + ["", *("Note: " + n for n in c["notes"]), *([""] + c["pair"]["lines"] if c.get("pair") else [])])


def load(path) -> dict:
    """A result file; ValueError says what is wrong with it."""
    p = Path(path)
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{p}: {type(e).__name__}: {e}") from None
    if not isinstance(r, dict) or not isinstance(r.get("health"), dict):
        raise ValueError(f"{p} has no health numbers (a result of the bench from 0.107.1 on is needed)")
    return r
