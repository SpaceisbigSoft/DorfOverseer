"""(0.119) Did a test game's own DF process run slow?

The night of 28 Dec: four games side by side ran at half pace for hours, and one of them at twice that as soon as it was closed
and opened again. The game times a fixed piece of Lua work once a game day (lua/ai-bridge-features.lua lua_yard, perf.jsonl
`lua_yard_ms`), the same in every fort and version: dear means a slow process. Here that is told in the bench's results, for each
process a run started; nothing is reopened for it. tools/read_game.py reads the same rows.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

SLOW = 1.4                  # times the quickest beside it: clearly slower (that night: 1.7 to 1.9)
ROWS = 3                    # rows a figure needs
BESIDE_S, BESIDE_MOST = 24 * 3600, 60      # results as old as this, and as many, are looked at


def _measured(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


def yards(rows) -> list[float]:
    return [r["lua_yard_ms"] for r in rows if isinstance(r, dict) and _measured(r.get("lua_yard_ms"))]


def middle(v) -> float | None:
    v = sorted(v)
    return v[len(v) // 2] if len(v) >= ROWS else None


def usual(runs) -> float | None:
    """What the work costs on a quick process: the least of the runs' lower quarters. runs: lists of ms."""
    return min((sorted(v)[(len(v) - 1) // 4] for v in runs if len(v) >= ROWS), default=None)


def of_process(rundir, since: str, until: str) -> dict | None:
    """One process of a run: {from, to, rows, lua_yard_ms}, from its perf rows between two local times (ISO); None with too few."""
    from perf import PERF_FILE, read_rows
    rows = [r for f in Path(rundir).glob(f"forts/*/{PERF_FILE}") for r in read_rows(f)]
    v = yards(r for r in rows if isinstance(r, dict) and since <= str(r.get("time") or "") <= until)
    return {"from": since, "to": until, "rows": len(v), "lua_yard_ms": middle(v)} if len(v) >= ROWS else None


def processes(res) -> list[dict]:
    p = res.get("processes") if isinstance(res, dict) else None
    return [x for x in p if isinstance(x, dict) and _measured(x.get("lua_yard_ms"))] if isinstance(p, list) else []


def beside(out: Path) -> dict:
    """{name: result} of the games of the same night: the results that lie by this one, or a folder over (one folder a game)."""
    out, found = Path(out), {}
    old = time.time() - BESIDE_S
    files = [f for f in (*out.parent.glob("*.json"), *out.parent.parent.glob("*/*.json")) if f.resolve() != out.resolve()]
    for f in list(dict.fromkeys(files)):
        try:
            if f.stat().st_mtime < old or len(found) >= BESIDE_MOST:
                continue
            res = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if processes(res):
            found[f.stem] = res
    return found


def words(name: str, res: dict, others: dict) -> list[str]:
    """A line for each process of `res` that ran clearly slower than the quickest of all (its own reopened one too)."""
    mine = [(x["lua_yard_ms"], f"this game from {str(x.get('from'))[11:16]}") for x in processes(res)]
    all_ = mine + [(x["lua_yard_ms"], n) for n, r in others.items() if n != name for x in processes(r)]
    if len(all_) < 2:
        return []
    best, who = min(all_)
    return [f"THE GAME'S PROCESS ran slow from {str(x.get('from'))[11:16]} to {str(x.get('to'))[11:16]}: {x['lua_yard_ms'] / best:.1f} times the "
            f"time of the quickest beside it for the same work ({x['lua_yard_ms']:g} ms, {best:g} in {who}): its pace says nothing of the fort or the code"
            for x in processes(res) if x["lua_yard_ms"] >= SLOW * best]


def tell(res: dict, out) -> list[str]:
    """`slow_process` put into a finished run's result; the lines. Never costs a result."""
    try:
        said = words(Path(out).stem, res, beside(Path(out))) if out and processes(res) else []
    except Exception as e:  # noqa: BLE001
        said = [f"whether this game ran slow could not be read: {type(e).__name__}: {e}"]
    if said:
        res["slow_process"] = said
    return said
