"""(0.117) What the handoff asks of the eighth game's first years, read from a run's own logs (for tools/read_game.py; standard Python alone).

marks(rows, watch, notes) -> {"type", "looked_from", "training", "room", "barracks", "depot", "deals", "wells", "meals", ...}; words(marks) -> lines.
Days are days of the fort's first year, 1 = 1 Granite, as in tools/type_played.py and docs/fort-types.md. The scene `found` counts from its
first look instead (day 15 of the year for fort B's embark), so its own number is told beside it for the depot."""

from __future__ import annotations

import re

TICKS, YEAR = 1200, 336
DEEP = 30                                       # levels: no cavern well went deeper before 0.116
GONE = re.compile(r"whole stack\(s\) of meals gone: (.*)")
STACK = re.compile(r"(?:^|; )(\d+) after \d+ days \(")


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _n(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _first(rows):
    return next(iter(rows), None)


def marks(rows: list, watch: list, notes: list) -> dict:
    """`rows` the journal, `watch` firsts-watch.jsonl, `notes` the lines of notes.log."""
    watch = [r for r in watch if _n(r.get("tick")) is not None]
    dates = [_d(r.get("date")) for r in rows]
    years = [d["year"] for d in dates if isinstance(d.get("year"), int)] + [int(r["tick"]) // (TICKS * YEAR) for r in watch]
    if not years:
        return {}
    begin = min(years) * YEAR * TICKS
    asked = []                                  # (day, rule, action, answer) of what the game took
    for r in rows:
        d, a, q = _d(r.get("date")), _d(r.get("action")), _d(r.get("result"))
        if r.get("kind") == "decision" and r.get("mode") != "dry-run" and q.get("ok") is True and isinstance(d.get("year"), int) and _n(d.get("tick")) is not None:
            asked.append(((d["year"] * YEAR * TICKS + int(d["tick"]) - begin) // TICKS + 1, str(r.get("rule")), a, q))
    looks = [((int(r["tick"]) - begin) // TICKS + 1, r.get("pop"), _d(r.get("f"))) for r in watch]

    def people(day):
        return next((n for d, n, _f in reversed(looks) if d <= day), None)

    def took(test):
        got = _first(x for x in asked if test(x[2]))
        return {"day": got[0], "people": people(got[0])} if got else None
    done = {a.get("project_id"): d for d, _rule, a, q in asked if a.get("type") == "finish_project"}
    out = {"type": _first(str(r["preset"]) for r in rows if r.get("kind") == "preset" and r.get("preset")), "looked_from": looks[0][0] if looks else None,
           "training": took(lambda a: a.get("type") == "squad_routine" and "training" in str(a.get("routine")).lower()),
           "room": took(lambda a: a.get("type") in ("gear_drill_zone", "squad_barracks")),
           "barracks": took(lambda a: a.get("type") == "start_project" and a.get("kind") == "barracks"),
           "depot_asked": took(lambda a: a.get("type") == "deep_depot" or a.get("kind") == "depot"),
           "depot": _first(d for d, _pop, f in looks if f.get("depot") is True),
           "deals": [{"day": d, "bought": _n(q.get("buy_value")), "given": _n(q.get("give_value")), "traded": q.get("traded") is True, "answer": q.get("answer")}
                     for d, _rule, a, q in asked if a.get("type") == "trade_deal"],
           "wells": [{"day": d, "levels": _n(q.get("drop")), "stands": done.get(q.get("project_id"))} for d, _rule, a, q in asked
                     if a.get("type") == "place_well" and True in (q.get("cavern"), a.get("cavern")) and not a.get("dry_run")],
           "no_well": next((str(_d(r.get("result")).get("error")) for r in reversed(rows) if _d(r.get("action")).get("type") == "place_well"
                            and _d(r.get("action")).get("cavern") is True and _d(r.get("result")).get("ok") is not True), None)}
    out["meals"] = []
    for line in notes:
        m = GONE.search(line)
        if m:
            at = re.match(r"\[([^\]]*)\]", line)
            out["meals"].append({"date": at[1] if at else "", "meals": sum(int(n) for n in STACK.findall(m[1])), "text": m[1]})
    return out


def _when(x, what: str) -> str:
    return f"{what}: never" if not x else f"{what}: day {x['day']}" + (f", {x['people']} dwarves on the map" if x["people"] is not None else "")


def words(m: dict, long: bool = False) -> list[str]:
    out = [_when(m["training"], "first training ordered") + "; " + _when(m["room"], "a room to train in") + "; " + _when(m["barracks"], "barracks level asked"),
           _when(m["depot_asked"], "depot asked") + "; stands: " + ("never" if m["depot"] is None else f"day {m['depot']}"
                                                                      + (f" ({m['depot'] - m['looked_from']} after the scene's first look)" if m["looked_from"] else ""))]
    closed = [d for d in m["deals"] if d["traded"]]
    first = sum(d["bought"] or 0 for d in closed if d["day"] <= YEAR)
    out.append("deals: " + ("; ".join(f"day {d['day']}: " + (f"bought for {d['bought']}, gave {d['given']}" if d["traded"] else f"not closed ({d['answer']})")
                                      for d in m["deals"]) + f"; bought in its first year: {first}" if m["deals"] else "none"))
    wells = [f"{w['levels']} levels" + (" (DEEPER THAN 30)" if (w["levels"] or 0) > DEEP else "") + f", asked on day {w['day']}, "
             + (f"finished on day {w['stands']}" if w["stands"] else "not finished") for w in m["wells"]]
    out.append("cavern wells: " + ("; ".join(wells) or "none" + (f"; last refused: {m['no_well'][:10_000 if long else 420]}" if m["no_well"] else "")))
    out.append("whole stacks of meals gone: " + (f"{len(m['meals'])} note(s), {sum(x['meals'] for x in m['meals'])} meals; "
               + "; ".join(f"[{x['date']}] {x['text'] if long else x['text'][:200]}" for x in (m["meals"] if long else m["meals"][:2])) if m["meals"] else "no note (written since 0.116)"))
    return out
