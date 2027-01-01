"""The rooms a real night's forts asked for, in their order, built once more with the fort's building spec: how many stand in the plan?

    python tools/replay_asked.py <asked.json> [out.png]      asked.json: {type of fort: [[start_project action, {..}]..]}
Not the fort's own rock, and each level is dug at once. Printed: in the plan, why not, and the uses that share a level.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT / "brain")]
import draw_specs as DS  # noqa: E402

PG, T = DS.PG, DS.T
LEAVE = ("max_elev", "min_elev", "floor", "plan", "style", "quiet", "work", "why", "type")


def main() -> int:
    asked = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for name, rows in asked.items():
        g = T.boot()
        DS.plan_of(g, DS.TYPES[name], 7)
        got, why, failed = collections.Counter(), collections.Counter(), collections.Counter()
        levels = collections.defaultdict(collections.Counter)
        for i, (a, _was) in enumerate(rows):
            a = {k: v for k, v in a.items() if k not in LEAVE}
            if a["kind"] in PG.KINDS and not any(a.get(k) for k in PG.HELD[1 if i >= 4 else 0:]) and a.get("join") != "band":
                a["grand"] = True
            try:
                r = T.py(g.S.start(g.t(a)))
            except Exception as e:  # noqa: BLE001  (a kind the drawn map's stand-ins don't know)
                failed[a["kind"] + ": " + str(e).splitlines()[0][-60:]] += 1
                continue
            if not r.get("ok"):
                failed[a["kind"] + ": " + str(r.get("error"))[:60]] += 1
                continue
            got["in" if r.get("grand") else "held" if a["kind"] in PG.KINDS and not a.get("grand") else "other kind" if a["kind"] not in PG.KINDS else "out"] += 1
            if a.get("grand") and not r.get("grand"):
                why[a["kind"] + ": " + str(r.get("not_in_plan"))[:70]] += 1
            levels[r.get("elevation", r.get("z"))][a["kind"]] += 1
            g.S.dig()
        print(f"## {name}: {len(rows)} asked {dict(got)}")
        print("   not in plan:", dict(why.most_common(6)))
        print("   failed:", dict(failed.most_common(5)))
        for z in sorted(levels, reverse=True):
            print("     ", z, dict(levels[z]), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
