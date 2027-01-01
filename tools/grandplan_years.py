"""(0.118 9.2) The grand plan's years on the model: is it asked for, drawn, and followed?

    python tools/grandplan_years.py --states <a fort's logs/forts/<fort>/states> [--from 252-spring] [--years 2] [--seed 1] [--dig 20]
    python tools/grandplan_years.py --state <report.json[.gz]> [--memory memory.json] ...

tools/play_forward.py runs the whole cycle of the overseer over a real report, `grandplan_on` on; what it says of the plan
is no stand-in's word: every `grand_plan` and `start_project` goes to the real Lua builder on the drawn map of
tests/test_109_grandplan.py, and the report's section comes from there. A level is dug --dig days after it was begun.
Printed: the day it was drawn, every level begun with where it went or why not, the voids' rings, the yearly line of the
journal and the package's measures: what a `long` with the switch on is judged by (brain/effects/court_grandplan.py).
--states: a real fort's own report of each season in turn, so what it asks for changes as that fort did. --state: one
report all the way; begun levels never change it, so the same few kinds are asked for.
What it can't show: the fort's own rock and what is dug in it, walking, hands.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]


SEASONS = ("spring", "summer", "autumn", "winter")


def seasons(folder, first: str | None = None) -> list[Path]:
    """The reports of a fort, a season each, from `first` ("252-spring") on."""
    def key(p):
        y, _, n = p.name.split(".")[0].partition("-")
        return int(y), SEASONS.index(n)
    ps = sorted(Path(folder).glob("[0-9]*-*.json*"), key=key)
    return [p for p in ps if not first or key(p) >= key(Path(first))]


def run(states: list, memory=None, years: float = 2, seed: int = 1, dig: int = 20, every: int = 2, say=print) -> dict:
    """states: the reports of the seasons to come, the first one first (the last one goes on)."""
    import overseer  # noqa: F401  (its modules first)
    import features
    import play_forward as PF
    import test_109_grandplan as T
    from effects import court_grandplan as E
    from planner_core import PLANNER_CONFIG
    features.load()
    g = T.boot()
    g.B.GRAND_SECONDS = 5                  # (0.120) os.clock is the wall's clock on Windows: beside 31 other tests 0.15 s a call drew no plan in a season
    g.S.begin("open")
    # (0.118) what each work marked, dug on its own day: `mark` takes the marks nobody has yet, `dig` digs one work's
    mark, dig_marks = g.lua.execute('''
        local W, B = ...
        return function(n) for _, t in pairs(W.tiles) do if t.designated and not t.work then t.work = n end end end,
        function(n, id)
            local other = {}
            for k, t in pairs(W.tiles) do if t.designated and t.work ~= n then other[k], t.designated = true, false end end
            local phases = {}
            for _, p in ipairs(B.load_projects().list) do if p.id ~= id then phases[p.id] = p.phase end end
            S.dig()
            for k, t in pairs(W.tiles) do if other[k] then t.designated = true elseif t.work == n then t.work = nil end end
            local d = B.load_projects()
            for _, p in ipairs(d.list) do p.phase = phases[p.id] or p.phase end
            B.save_projects(d)
        end''', g.W, g.B)
    out = {"levels": [], "rings": 0, "drawn": None, "rows": [], "measures": {}, "asked": Counter()}

    class Fort(PF.Fort):
        """play_forward's bridge, but for the plan: that is asked of the real builder."""
        due: list = []
        at = works = 0

        def begun(self, day, project=None):
            type(self).works += 1
            mark(self.works)
            self.due.append((day, self.works, project))

        @property
        def start(self):
            d = states[0]["date"]
            return d["year"] * PF.YEAR + d["tick"]

        def state(self, *a, **k):
            n = min(self.days // 84, len(states) - 1)
            if n != self.at:
                self.at, self.season = n, None
                self.first = {k: v for k, v in states[n].items() if not k.startswith("_") and k not in ("unattended", "urgent_pace", "tier")}
            s = super().state(*a, **k)
            day = self.days
            g.S.tick = 1000 + day * 1200
            for e in sorted((e for e in self.due if e[0] <= day), key=lambda e: e[:2]):      # (0.118) each on its own day
                self.due.remove(e)
                dig_marks(e[1], e[2])
            s["grand_plan"] = T.py(g.B.grand_report())
            return s

        def act(self, a):
            out["asked"][a.get("type")] += 1
            if a.get("type") not in ("grand_plan", "start_project") or a.get("dry_run"):
                return super().act(a)
            self.asked += 1
            if a["type"] == "grand_plan":
                r = T.py(g.B.grand_compose(g.t(dict(a, seed=seed)), None, False) if a.get("step") == "compose" else g.B.grand_step(False))
                if r.get("step") == "composed":
                    out["drawn"] = self.days
                    say(f"day {self.days}: drawn: {r['levels']} levels, {r['rooms']} rooms, likeness {r['likeness']}")
                elif r.get("ok") and a.get("step") == "void":
                    out["rings"] += 1
                    self.begun(self.days + 4)
                return r
            r = T.py(g.B.start_project(g.t(a), g.t({"year": 250, "tick": 0}), False))
            if r.get("ok") and (r.get("how") in ("free_room", "extension") or r.get("reused")):
                say(f"day {self.days}: {a['kind']}: into a level that stands")
            elif r.get("ok"):
                self.begun(self.days + dig, r.get("project_id"))
                out["levels"].append((self.days, a["kind"], bool(r.get("grand")), a.get("grand") is True, r.get("not_in_plan")))
                say(f"day {self.days}: {a['kind']}{' for ' + str(a['need']) if a.get('need') else ''}{' urgent' if a.get('urgent') else ''}: "
                    + ("in the plan" if r.get("grand") else f"elsewhere ({r.get('not_in_plan') or 'not offered'})"))
            return r

    was, PF.Fort, on = PF.Fort, Fort, PLANNER_CONFIG["grandplan_on"]
    PLANNER_CONFIG["grandplan_spec_on"] = "--spec" in sys.argv
    PLANNER_CONFIG["grandplan_on"] = True
    try:
        out["rows"] = PF.play(states[0], memory, (), years, every)
    finally:
        PF.Fort, PLANNER_CONFIG["grandplan_on"] = was, on
    log = Path(os.environ["DFAI_LOG_DIR"])
    out["journal"] = [r for f in sorted(log.rglob("journal*.jsonl"), key=lambda f: f.stat().st_mtime) for line in f.read_text(encoding="utf-8").splitlines()
                      if '"grand_plan"' in line for r in [json.loads(line)] if r.get("kind") == "grand_plan"]
    ext = next((json.loads(f.read_text(encoding="utf-8")) for f in log.rglob("memory.json")), None)
    out["book"] = _find(ext, "grandplan") if ext else None
    rep = {"grand_plan": T.py(g.B.grand_report()), "_grand": (out["book"] or {}).get("book")}
    out["measures"] = {m["name"]: m["read"](rep) for m in E.MEASURES}
    return out


def _find(o, key):
    if isinstance(o, str) and key in o:
        try:
            o = json.loads(o)
        except ValueError:
            return None
    if isinstance(o, dict):
        if isinstance(o.get(key), dict):
            return o[key]
        for v in o.values():
            if (r := _find(v, key)) is not None:
                return r
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spec", action="store_true", help="grandplan_spec_on too")
    ap.add_argument("--state")
    ap.add_argument("--states")
    ap.add_argument("--from", dest="first")
    ap.add_argument("--memory")
    ap.add_argument("--years", type=float, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--dig", type=int, default=20)
    a = ap.parse_args()
    os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-plan-")
    os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")
    import play_forward as PF
    if not a.state and not a.states:
        ap.error("--states or --state")
    r = run([PF.read(p) for p in seasons(a.states, a.first)] if a.states else [PF.read(a.state)], PF.read(a.memory) if a.memory else None, a.years, a.seed, a.dig)
    n = Counter((k, i) for _d, k, i, _o, _w in r["levels"])
    print(f"drawn on day {r['drawn']}; {len(r['levels'])} levels begun, {sum(1 for x in r['levels'] if x[2])} in the plan; {r['rings']} rings cut")
    print("by kind (in, elsewhere): " + ", ".join(f"{k} {n[k, True]}, {n[k, False]}" for k in sorted({k for k, _ in n})))
    for j in r["journal"]:
        print("journal:", j.get("text") or {k: v for k, v in j.items() if k in ("step", "why", "void", "likeness", "genes")})
    for name, v in r["measures"].items():
        print(f"{name}: {v}")
    print("most asked:", ", ".join(f"{k} {n}" for k, n in r["asked"].most_common(12)))
    print("the brain's own faults:", (r["rows"][-1]["fails"] if r["rows"] else None) or "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
