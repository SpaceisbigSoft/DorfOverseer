"""What the tests of the deaths (test_117_deaths_*.py) share: a kept report made calm, and what goes out on it."""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in ("tools", "brain", "tests"):
    if str(ROOT / _p) not in sys.path:
        sys.path.insert(0, str(ROOT / _p))

import death_cases as D  # noqa: E402
import planner  # noqa: E402
from planner_core import Memory  # noqa: E402
from replay_states import later  # noqa: E402

HERE = ROOT / "tests" / "fixtures" / "f117"


def report(name):
    p = HERE / f"{name}.json.gz"
    s = json.loads(gzip.decompress(p.read_bytes())) if p.is_file() else D.read(name)
    s = {k: v for k, v in s.items() if not k.startswith("_") or k == "_errors"}
    s["others_on_map"]["threats"], s["civ_alert"] = [], False
    return s


def sent(s0, days=(0, 1, 2)):
    """[(look, action, rule)] of all that goes out."""
    m, out = Memory(), []
    for d in days:
        s = later(copy.deepcopy(s0), d)
        planner.note_cycle(s, m)
        props, _ = planner.plan(s, m)
        go, _ = planner.select(props, s, m)
        planner.record([(p, {"ok": True}) for p in go], s, m)
        out += [(d, p.action, p.rule) for p in go]
    return out


def kinds(rows):
    return {a["type"] for _d, a, _r in rows}
