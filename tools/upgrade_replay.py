"""An old fort's upgrade, played without a game (0.114): its last report and its old memory through the whole cycle
of this checkout, day by day.

    python tools/upgrade_replay.py --state <report.json[.gz]> --memory memory.json [--days 28] [--tree <checkout>] [--json out.json]

The first day has four cycles, then one a day (the first game hour, day and month: a fort makes a cycle a game day).
Each action is answered ok and nothing in the fort changes but what `answer` plays: a squad disbanded or trimmed is
gone, a new one is there, a switch stands as it was set. Two trees over the same report show what the new one does more:
    ... --tree /tmp/old --json old.json;  ... --json new.json --against old.json
Printed: the actions a day, each step's first time, and (0.117) what both do but the new one oftener, sooner or in larger numbers.
The way back: `--memory-out m.json` here, then `--tree /tmp/old --memory m.json`.
What it can't show: what the game does with an action, and the report's new sections (an old report has none).
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

DAY, YEAR = 1200, 336 * 1200
MONTHS = ["Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone", "Timber",
          "Moonstone", "Opal", "Obsidian"]
QUIET = {"report_status", "ledger_set", "set_learned", "set_culture", "save_memory", "batch"}


def read(path) -> dict:
    p = Path(path)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    return json.loads(raw.decode("utf-8"))


def last_day(memory: dict | None) -> int:
    """The last day the memory knows (its timeline): a report from before it would wipe its holds."""
    try:
        rows = json.loads(memory["kinds"]["timeline"])["data"]["timeline"]["days"]
        return int(rows[-1][0])
    except (KeyError, IndexError, TypeError, ValueError):
        return 0


class Fort:
    """The stand-in for the bridge."""

    def __init__(self, state: dict, memory: dict | None, version: str | None):
        for k in [k for k in state if k.startswith("_") or k in ("unattended", "urgent_pace", "tier")]:
            state.pop(k)
        d = state["date"]
        self.start = max(d["year"] * YEAR + d["tick"], (last_day(memory) + 1) * DAY)
        self.now, self.first, self.sent = self.start, state, []
        if version and "bridge_version" in state:
            state["bridge_version"] = version
        self.version = {"recipes": [], "tools": [], "bridge_version": version}
        self.saved = {k: {"fort": memory["fort"], "text": t} for k, t in memory["kinds"].items()} if memory else {}

    def state(self, include_units=True, tier=None) -> dict:
        s = copy.deepcopy(self.first)
        year, tick = divmod(self.now, YEAR)
        d = tick // DAY
        s["date"].update(year=year, tick=tick, day=d % 28 + 1, month=MONTHS[d // 28],
                         season=("spring", "summer", "autumn", "winter")[d // 84])
        return s

    def events(self) -> list:
        return []

    def act(self, a):
        if a.get("type") not in QUIET:
            self.sent.append([(self.now - self.start) // DAY, a])
        return self.answer(a)

    def answer(self, a) -> dict:
        t, mil = a.get("type"), self.first.get("military")
        squads = mil.get("squads") if isinstance(mil, dict) else None
        tr = (self.first.get("settings") or {}).get("traits") if isinstance(self.first.get("settings"), dict) else None
        if t == "apply_preset" and a.get("upgrade") and isinstance(tr, dict) and tr.get("militarism") == 150:
            tr["militarism"] = 124           # (lua/ai-overseer-settings.lua upgrade_preset)
            return {"ok": True, "upgrade": {"done": True, "was": 150, "now": 124}, "settings": copy.deepcopy(self.first["settings"])}
        if t == "ledger_set" and isinstance(self.first.get("ledger"), (dict, list)):     # (Lua's empty table comes as [])
            self.first["ledger"] = copy.deepcopy(a.get("values"))
        if t == "squad_trim" and isinstance(squads, list) and not a.get("dry_run"):
            gone = 0
            rows = sorted(squads, key=lambda q: (q.get("id") not in (a.get("disband"), a.get("first")),
                                                 (q.get("power") or {}).get("skill") or 0))
            for q in rows:
                n = min(int(q.get("members") or 0), int(a.get("count") or 0) - gone)
                q["members"], gone = int(q.get("members") or 0) - n, gone + n
            mil["squads"] = [q for q in squads if q["members"] > 0]
            for part, key, by in ((mil, "soldiers", -1), (mil, "soldiers_all", -1), (self.first.get("dwarves"), "in_squads", -1),
                                  (self.first.get("dwarves"), "work_capable", 1)):
                if isinstance(part, dict) and isinstance(part.get(key), int):
                    part[key] += by * gone
            self.home = getattr(self, "home", 0) + gone
            return {"ok": True, "removed": [{"unit_id": 9_000_000 + self.home - i} for i in range(gone)]}
        return {"ok": True}

    def status(self):
        return {"halted": False, "decisions": {}}

    def report(self, *a, **k):
        return {"ok": True}

    def load_memory(self):
        return {"kinds": {k: dict(v) for k, v in self.saved.items()}}

    def save_memory(self, payload):
        for k, t in payload["kinds"].items():
            self.saved[k] = {"fort": payload["fort"], "text": t}
        return True


def play(state: dict, memory: dict | None, days: int = 28) -> dict:
    """{"rows": [{"day", "rule", "action", "why"}], "said": [...], "fort": Fort}. The brain must be on sys.path and
    DFAI_LOG_DIR an empty folder."""
    import overseer
    from expected_bridge import EXPECTED_BRIDGE_VERSION
    fort = Fort(copy.deepcopy(state), copy.deepcopy(memory), EXPECTED_BRIDGE_VERSION)
    said, rows = [], []
    was_say, was_journal, real = overseer.say, overseer.journal, time.time
    overseer.say = lambda m: said.append([(fort.now - fort.start) // DAY, m])

    def journal(e):
        if e.get("kind") == "action" or isinstance(e.get("action"), dict):
            rows.append({"day": (fort.now - fort.start) // DAY, "rule": e.get("rule"), "action": e.get("action"),
                         "why": e.get("reason"), "result": e.get("result")})
    overseer.journal = journal
    overseer.MEMORY_CACHE.clear()
    wall = real()
    try:
        for step in [0, 300, 600, 900] + [DAY * n for n in range(1, days + 1)]:
            fort.now = fort.start + step
            time.time = lambda: wall + step / 12           # 100 s a game day
            overseer.one_cycle(fort, autopilot=True, controls={"halted": False, "decisions": {}, "unattended": True})
    finally:
        time.time = real
        overseer.say, overseer.journal = was_say, was_journal
    kept = {k: v["text"] for k, v in fort.saved.items()}
    return {"rows": rows, "said": said, "sent": fort.sent,
            "memory": {"fort": next(iter(fort.saved.values()))["fort"], "kinds": kept} if kept else None}


def heavier(new: list, old: list) -> list[tuple]:
    """[(target, new, old)] of what both do, each {"n": times, "first": day, "amount": the largest}: asked at least twice as
    often (3 times more), for twice the amount, or a week earlier."""
    def book(rows):
        out: dict = {}
        for r in rows:
            a = r["action"]
            b = out.setdefault(target(a), {"n": 0, "first": r["day"], "amount": 0})
            n = next((a[k] for k in ("amount", "count", "max") if isinstance(a.get(k), int)), 0)
            b["n"], b["amount"] = b["n"] + 1, max(b["amount"], n)
        return out
    x, y = book(new), book(old)
    return [(t, x[t], y[t]) for t in x if t in y and (x[t]["n"] >= max(2 * y[t]["n"], y[t]["n"] + 3)
            or x[t]["amount"] >= 2 * y[t]["amount"] > 0 or x[t]["first"] <= y[t]["first"] - 7)]


def target(a: dict) -> tuple:
    """What an action is about, without its counts."""
    return (a.get("type"), *(str(a[k]) for k in ("recipe", "kind", "job", "what", "squad_id", "disband", "unit_id", "zone_id", "building_id",
                                                 "key", "name", "office", "id", "tool", "on") if a.get(k) is not None))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--state", required=True)
    ap.add_argument("--memory")
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--tree", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--json")
    ap.add_argument("--against")
    ap.add_argument("--memory-out", help="the memory as the run leaves it, for --memory of a run with the older --tree: the way back")
    a = ap.parse_args()
    os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-upgrade-")
    os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")
    sys.path[:0] = [str(Path(a.tree).resolve() / "brain")]
    out = play(read(a.state), read(a.memory) if a.memory else None, a.days)
    if a.json:
        Path(a.json).write_text(json.dumps(out, default=str), encoding="utf-8")
    if a.memory_out and out["memory"]:
        Path(a.memory_out).write_text(json.dumps(out["memory"]), encoding="utf-8")
    before = read(a.against)["rows"] if a.against else []
    old = {target(r["action"]) for r in before}
    first: dict = {}
    for r in out["rows"]:
        first.setdefault(target(r["action"]), r)
    print("actions a day:", dict(sorted(Counter(r["day"] for r in out["rows"]).items())))
    for t, r in first.items():
        if t not in old:
            print(f"day {r['day']:>2} {r['rule']}: {json.dumps(r['action'], default=str)[:170]} | {str(r['why'])[:200]}")
    for t, x, y in heavier(out["rows"], before):
        print(f"more or sooner: {' '.join(t)[:120]}: {x['n']} times from day {x['first']}, at most {x['amount']}; before {y['n']}, day {y['first']}, {y['amount']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
