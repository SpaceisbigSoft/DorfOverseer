"""(0.118 release) The real step 0.109.3 -> 0.118: the forts' memory and rules are taken over, and their first days hold
nothing drastic.

A, B, C and F by their real memory and last reports of 24 Dec 2026. B once more by the first report the new Lua gave of the same
save (a copy of it, 27 Dec 2026, its mark of a copy taken out): the only one with the new sections.

    python tests/test_118_release_step.py
"""

from __future__ import annotations

import gzip
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-test-")
os.environ["DFAI_STRATEGIST_SHADOW"] = "0"
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

import upgrade_replay as R  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f114_upgrade"
# what an old fort must not meet on its first days with nobody there: people sent away or drafted, a way shut or a seal
# opened, a level given up, a building taken down
DRASTIC = {"expel_dwarf", "make_squad", "squad_fill", "cut_entrance", "close_threatened_gates", "pull_gate", "seal_cavern", "seal_well_stairs", "cancel_project",
           "remove_crossing", "remove_workshops", "cross_cavern", "killer_cell", "civ_alert"}
FORTS = {"a": "a-report", "b": "b-report", "c": "c-report", "f": "f-report", "b, by the new Lua": "b-report-0.118"}
_PLAYED: dict = {}


def read(name):
    return json.loads(gzip.decompress((FIX / f"{name}.json.gz").read_bytes()).decode("utf-8"))


def played(f):
    if f not in _PLAYED:
        _PLAYED[f] = R.play(read(FORTS[f]), read(f"{f[0]}-memory"), 3)
    return _PLAYED[f]


def data(memory):
    return {k: json.loads(t)["data"] for k, t in memory["kinds"].items()}


@test("what each fort remembers is still there after the new version's first days: every field, its culture, its story, its days")
def _():
    for f in FORTS:
        was, now = data(read(f"{f[0]}-memory")), data(played(f)["memory"])
        assert set(was) <= set(now), (f, set(was) - set(now))
        for kind, d in was.items():
            assert set(d) <= set(now[kind]), (f, kind, set(d) - set(now[kind]))
        assert set(was["chronicle"]["culture"]) <= set(now["chronicle"]["culture"]), f
        days = [r[0] for r in was["timeline"]["timeline"]["days"]]
        assert days[-1] in [r[0] for r in now["timeline"]["timeline"]["days"]], f


@test("the first three days: no draft, nobody sent away, no gate shut, no level given up; at most one squad goes home whole, on day 2")
def _():
    for f in FORTS:
        rows = played(f)["rows"]
        assert sum(r["day"] == 0 for r in rows) <= 60, f
        assert not [r["action"] for r in rows if r["action"]["type"] in DRASTIC], (f, [r["action"] for r in rows if r["action"]["type"] in DRASTIC])
        home = [(r["day"], r["action"]["count"], "disband" in r["action"]) for r in rows if r["action"]["type"] == "squad_trim"]
        assert sum(n for _, n, whole in home if not whole) <= 6, (f, home)
        whole = [(d, n) for d, n, w in home if w]
        assert len(whole) <= 1 and all(d >= 2 and n <= 10 for d, n in whole), (f, home)


@test("the owner's sliders and rules, read by the new Lua, are those of the old one: Militarism alone went from 150 to 124")
def _():
    def flat(d, p=""):
        out = {}
        for k, v in d.items():
            out.update(flat(v, f"{p}{k}.") if isinstance(v, dict) else {p + k: v})
        return out
    old, new = flat(read("b-report")["settings"]), flat(read("b-report-0.118")["settings"])
    assert len(old) > 100 and not set(old) - set(new), set(old) - set(new)
    assert {k: (v, new[k]) for k, v in old.items() if new[k] != v} == {"traits.militarism": (150, 124)}


@test("docs/install-0118.md and docs/upgrade.md name the same first fort, the version to go back to and its commit")
def _():
    page, long = ((ROOT / "docs" / n).read_text(encoding="utf-8") for n in ("install-0118.md", "upgrade.md"))
    assert len(page.split()) < 700, "one page"
    first = {re.search(p, t).group(1) for p, t in ((r"First fort: ([A-F])\b", page), (r"one fort alone, ([A-F])\b", long))}
    assert len(first) == 1, first
    assert f"Start keeper {first.copy().pop()}.bat" in page and all("0.109.3" in t and "6b0f949a" in t for t in (page, long))


if __name__ == "__main__":
    finish()
