"""(0.117, 3.1) Every work order of a run from placed to ended, out of its journal: finished, taken off (by cause), still open.

    python tools/order_trace.py <fort folder with journal.jsonl> [...] [--list]

A fort folder is <run>/forts/<fort> or logs/forts/<fort>. "Finished" is inferred: placed, never cancelled by the AI, and not in the
last kept order book or saved state (an order the player or DF took off counts so too). Stuck: want of hands, material, worker or
bench, and the sweep's; what the AI took back for a better reason (its stone wanted elsewhere, a copy, meals enough) is told apart.
--list: each order that was taken off."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

DAY, YEAR = 1200, 403200
OWN = ("sale_yields", "drink_fruit", "order_remake", "farms_table", "stock_word", "order_over", "mood", "stone")


def _rows(path: Path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for line in text.splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if isinstance(o, dict):
            yield o


def _day(o: dict) -> float:
    d = o.get("date") or {}
    return ((d.get("year") or 0) * YEAR + (d.get("tick") or 0)) / DAY


def cause(rule: str, reason: str) -> str:
    if "and this one hasn" in reason:
        return "copy"
    if rule in OWN:
        return "own: " + rule
    m = re.search(r"; (for want of \w+(?: \w+)?|at a bench gate|suspended): (.*)", reason)
    return f"stuck {m[1]}: {re.sub(r'[0-9]+', 'N', m[2])[:60]}" if m else "stuck, no cause said"


def trace(fort: Path) -> dict:
    """{order id: {recipe, amount, rule, at, end, why}}, days; what was open at the end has no `end` and open = True."""
    out: dict = {}
    logs = sorted(fort.glob("journal.[0-9].jsonl"), reverse=True) + [fort / "journal.jsonl"]
    for o in (o for f in logs for o in _rows(f)):
        a, r = o.get("action"), o.get("result")
        if o.get("kind") != "decision" or not isinstance(a, dict) or not isinstance(r, dict) or r.get("ok") is not True or a.get("dry_run"):
            continue
        if a.get("type") in ("work_order", "order_instrument") and r.get("order_id") is not None:
            out[r["order_id"]] = {"recipe": a.get("recipe") or "instrument", "amount": r.get("amount"), "rule": o.get("rule"), "at": _day(o)}
        elif a.get("type") == "cancel_work_order":
            e = out.setdefault(a.get("order_id"), {"recipe": a.get("stuck") or "?", "amount": None, "rule": None, "at": None})
            e.update(end=_day(o), why=cause(str(o.get("rule")), str(o.get("reason"))))
    for i in _open(fort):
        if i in out and "end" not in out[i]:
            out[i]["open"] = True
    return out


def _open(fort: Path) -> set:
    try:
        w = json.loads((fort / "memory.json").read_text(encoding="utf-8"))["kinds"]["working"]
        w = json.loads(w) if isinstance(w, str) else w
        return {int(k) for k in _find(w, "order_life")["open"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    seasons = ("spring", "summer", "autumn", "winter")
    states = sorted((p for p in fort.glob("states/*.json") if p.stem.split("-")[-1] in seasons),
                    key=lambda p: (p.stem.split("-")[0], seasons.index(p.stem.split("-")[-1])))
    try:
        return {o["id"] for o in json.loads(states[-1].read_text(encoding="utf-8")).get("orders") or []} if states else set()
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def _find(o, key):
    if isinstance(o, dict):
        if key in o:
            return o[key]
        for v in o.values():
            got = _find(v, key)
            if got is not None:
                return got
    return None


def main(argv: list) -> int:
    forts = [Path(a) for a in argv if not a.startswith("--")]
    if not forts:
        print(__doc__)
        return 2
    for fort in forts:
        t = trace(fort)
        off = [e for e in t.values() if "end" in e]
        stuck = [e for e in off if e["why"].startswith("stuck")]
        still = sum(1 for e in t.values() if e.get("open"))
        ended = len(t) - still
        print(f"{fort.name}: {len(t)} orders, {ended - len(off)} finished, {len(off)} taken off, {still} open; "
              f"stuck {len(stuck)}, {100 * len(stuck) / max(1, ended):.1f}% of the ended")
        for why, n in Counter(e["why"] for e in off).most_common():
            days = sum(e["end"] - e["at"] for e in off if e["why"] == why and e["at"] is not None)
            kinds = Counter(e["recipe"] for e in off if e["why"] == why).most_common(5)
            print(f"  {n:4} {round(days):6} days  {why}: " + ", ".join(f"{k} {v}" for k, v in kinds))
        if "--list" in argv:
            for i, e in sorted(t.items()):
                if "end" in e:
                    print(f"    {i} {e['recipe']} x{e['amount']} ({e['rule']}): "
                          + (f"{e['end'] - e['at']:.0f} days, " if e["at"] is not None else "") + e["why"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
