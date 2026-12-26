"""What a bench run costs in real minutes (0.107.1): each run's line in the
slot's logs/scenario-runs/times.jsonl, and an estimate for the next one.

The game runs at some 100 ticks a second whatever is staged, so a run's length
is its game days. An estimate comes from the scenario's own past runs of the
same length (the middle one); else from what a game day cost in all past runs;
else from what was measured on 23 Dec (START_MIN, DAY_MIN; 11 dwarves).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

START_MIN = 2.3         # the copy, the game's start, the load, the first cycle, the end
DAY_MIN = 0.2           # 1200 ticks at 100 a second
MOON_WAIT = 12          # game days until a phase comes, about
KEEP = 5                # a scenario's newest runs, for its estimate


def path(slot_dir) -> Path:
    return Path(slot_dir) / "logs" / "scenario-runs" / "times.jsonl"


def row(res: dict) -> dict | None:
    """One line of a result (an old one without `minutes`: by its own start and end)."""
    if not isinstance(res, dict) or not res.get("scenario") or res.get("dry_run"):
        return None
    m = res.get("minutes")
    if not isinstance(m, (int, float)):
        try:
            m = (datetime.fromisoformat(res["ended"]) - datetime.fromisoformat(res["started"])).total_seconds() / 60
        except (KeyError, TypeError, ValueError):
            return None
    days = res.get("game_days", res.get("played_days"))
    return {"run_id": res.get("run_id"), "scenario": res["scenario"], "outcome": res.get("outcome"), "minutes": round(m, 1),
            "days": res.get("days"), "game_days": days, "population": res.get("population"), "started": res.get("started")}


def record(slot_dir, res: dict) -> None:
    r, p = row(res), path(slot_dir)
    if r:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")


def past(slot_dir=None, results=None) -> list[dict]:
    """Every run known: the slot's own lines, and the result files under a folder."""
    out, seen = [], set()

    def add(r):
        if isinstance(r, dict) and r.get("scenario") and isinstance(r.get("minutes"), (int, float)) \
                and r.get("run_id") not in seen:
            out.append(r)
            if r.get("run_id"):
                seen.add(r["run_id"])
    if slot_dir:
        try:
            for line in path(slot_dir).read_text(encoding="utf-8").splitlines():
                try:
                    add(json.loads(line))
                except ValueError:
                    continue
        except OSError:
            pass
    if results and Path(results).is_dir():
        for p in sorted(Path(results).glob("**/*.json"))[-500:]:
            try:
                add(row(json.loads(p.read_text(encoding="utf-8"))))
            except (OSError, ValueError):
                continue
    return sorted(out, key=lambda r: str(r.get("started") or ""))


def _mid(v: list) -> float:
    v = sorted(v)
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


def estimate(name: str, sc: dict, days: float | None, rows: list[dict]) -> tuple[float, str]:
    """(real minutes, on what this rests). `days`: the deadline asked for, or None."""
    want = days or sc["days"]
    # (one void before its days were played says nothing of the length)
    own = [r["minutes"] for r in rows if r["scenario"] == name and r.get("outcome") in ("pass", "fail")
           and r.get("days") == want][-KEEP:]
    if own:
        return round(_mid(own), 1), f"{len(own)} past run(s)"
    rate = [max(0.0, r["minutes"] - START_MIN) / r["game_days"] for r in rows
            if isinstance(r.get("game_days"), (int, float)) and r["game_days"] >= 3]
    w = sc["when"]
    wait = 45 if w.get("hurry") == "reserve" else 12 if w.get("hurry") else w["day"] if "day" in w else w["days"] if "ready" in w else MOON_WAIT        # (ready: at most)
    per = _mid(rate) if rate else DAY_MIN
    return round(START_MIN + per * (wait + want), 1), \
        f"no past run; {per:.2f} min a game day" + (f" in {len(rate)} other run(s)" if rate else ", measured 23 Dec")
