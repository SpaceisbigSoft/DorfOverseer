"""(P0-7) The replay gate (tools/replay_states.py) on 30 season reports of the
5 Dec run (tests/fixtures/f106/states): this tree against itself shows no
difference; planted faults (a rule gone, a rule raising, a number changed, a
step no longer let go, an import that fails) are each caught.

    python tests/test_106_replay.py
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "tools"))
import replay_states as R  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f106" / "states"
FEW = [str(STATES / f"{n}.json.gz") for n in ("a-y250-winter", "b-y252-summer", "c-y253-autumn", "d-y250-summer",
                                              "e-y254-winter", "f-y254-autumn")]


def gate(new, *more, base=ROOT, states=FEW) -> tuple[int, str, dict]:
    with tempfile.TemporaryDirectory() as d:
        out, js = io.StringIO(), Path(d) / "out.json"
        with contextlib.redirect_stdout(out):
            code = R.main(["--base", str(base), "--new", str(new), "--states", *states, "--json", str(js), *more])
        return code, out.getvalue(), json.loads(js.read_text(encoding="utf-8")) if js.is_file() else {}


@contextlib.contextmanager
def planted(code: str):
    """A copy of this tree's brain with some code added at the end of planner.py."""
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(ROOT / "brain", Path(d) / "brain", ignore=shutil.ignore_patterns("__pycache__"))
        with open(Path(d) / "brain" / "planner.py", "a", encoding="utf-8") as f:
            f.write("\n\n" + code)
        yield d


@test("30 reports, six forts, all seasons, 7 to 90+ dwarves, under 3 MB")
def _():
    files = sorted(STATES.glob("*.json.gz"))
    assert len(files) == 30, len(files)
    assert sum(f.stat().st_size for f in files) < 3_000_000
    pops = [R.read_state(f)["dwarves"]["total"] for f in files]
    assert min(pops) == 7 and max(pops) > 90, pops
    assert {f.name[0] for f in files} == set("abcdef")
    assert {f.name.split("-")[2].split(".")[0] for f in files} == {"spring", "summer", "autumn", "winter"}


@test("the tree against itself: no difference, no crash, and it plans something in every cycle")
def _():
    code, text, d = gate(ROOT, "--strict", "--reach", states=[str(STATES)])
    assert code == 0 and "No differences." in text, text[-1500:]
    assert d["rules"] == {} and d["loud"] == [] and d["crashes"] == [], text[-1500:]
    assert d["reach"]["proposed"] > 100 and "drink" in d["reach"]["states"], d["reach"]["proposed"]
    assert "drink" not in d["reach"]["never"] and d["reach"]["never"], d["reach"]["never"][:5]


@test("a survival rule that no longer proposes is loud; --expect lets a meant one pass")
def _():
    drop = ("_plan0 = plan\n\ndef plan(*a, **k):\n    p, n = _plan0(*a, **k)\n"
            "    return [x for x in p if x.rule != 'drink'], n\n")
    with planted(drop) as t:
        code, text, d = gate(t)
        assert code == 1, text[-1500:]
        assert [(e["what"], e["rule"], e["class"]) for e in d["loud"]
                if e["rule"] == "drink"] == [("gone", "drink", "survival")], d["loud"]
        assert d["rules"]["drink"]["gone"] and not d["rules"]["drink"]["added"], d["rules"]["drink"]
        assert "DISAPPEARED" in text and "GONE  survival drink" in text, text[-1500:]
        others = {e["rule"] for e in d["loud"]}
        code, text, _d = gate(t, "--expect", ",".join(others))
        assert code == 0 and "[expected]" in text, text[-1500:]


@test("a rule that raises is a new crash (old ones in both trees are not)")
def _():
    bad = "def design_rule(*a, **k):\n    raise KeyError('planted')\n"
    with planted(bad) as t:
        code, text, d = gate(t)
        assert code == 1 and "NEW CRASH: rule design_rule: KeyError" in text, text[-1500:]
        code, text, d = gate(t, base=t)
        assert code == 0 and not any(c["new"] for c in d["crashes"]) and d["crashes"], text[-1500:]


@test("one of two gates' steps gone in the first cycle is loud too; a feature left out is a crash")
def _():
    row = ["gates", "pull", '{"id": 1}', 1, "defence", "", "why"]
    two = row[:2] + ['{"id": 2}'] + row[3:]
    d = R.compare({"rows": {"x": [[row, two]]}, "crashes": []}, {"rows": {"x": [[two]]}, "crashes": []})
    assert [(e["what"], e["rule"]) for e in d["loud"]] == [("fewer", "gates")] and '"id": 1' in d["loud"][0]["example"], d
    held = two[:5] + ["action limit for this cycle reached", "why"]
    d = R.compare({"rows": {"x": [[two]]}, "crashes": []}, {"rows": {"x": [[held]]}, "crashes": []})
    assert [e["what"] for e in d["loud"]] == ["waits"], d            # defence: never only "squeezed"
    left_out = ("_plan0 = plan\n\ndef plan(*a, **k):\n    p, n = _plan0(*a, **k)\n"
                "    return p, n + ['rule feature_x failed (config: y is taken by the base); left out, the others ran']\n")
    with planted(left_out) as t:
        code, text, _d = gate(t)
        assert code == 1 and "NEW CRASH: rule feature_x" in text, text[-1500:]


@test("select() raising is a crash, and the steps it let go are loud")
def _():
    with planted("def select(*a, **k):\n    raise ValueError('planted')\n") as t:
        code, text, d = gate(t)
        assert code == 1 and any(c["who"] == "select (whole)" for c in d["crashes"]), text[-1500:]
        assert any(e["what"] == "waits" for e in d["loud"]), d["loud"][:3]


@test("a changed number shows as changes, a changed priority as moves, and neither as a crash")
def _():
    with planted("PLANNER_CONFIG['drink_per_dwarf'] *= 1.5\n") as t:
        code, text, d = gate(t)
        assert d["rules"] and not d["crashes"], text[-1500:]
        assert {"drink", "farms"} & set(d["rules"]), sorted(d["rules"])
    move = ("_plan0 = plan\n\ndef plan(*a, **k):\n    p, n = _plan0(*a, **k)\n"
            "    for x in p:\n        x.priority += x.rule == 'meal_cheap'\n    return p, n\n")
    with planted(move) as t:
        code, text, d = gate(t)
        assert d["rules"]["meal_cheap"]["moved"], text[-1500:]
        assert code == 0 and {e["what"] for e in d["loud"]} <= {"squeezed"}, text[-1500:]
        assert gate(t, "--strict")[0] == 1


@test("a tree that can't be imported, or no states, is a failure, never a clean result")
def _():
    with planted("import no_such_module_planted\n") as t:
        code, text, _d = gate(t)
        assert code == 2 and "REPLAY FAILED" in text and "no_such_module_planted" in text, text[-1500:]
    assert gate(ROOT, states=[str(STATES / "none-*.json")])[0] == 2


if __name__ == "__main__":
    finish()
