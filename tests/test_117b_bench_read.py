"""(0.117, second round) The page of a game that holds none of the old games' files must not say that they were "not played, or
stopped before": every page of the ninth game would have begun its "Missing" with four parts nobody asked for."""
import json
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / x) for x in ("tools", "brain")]
import read_game as R  # noqa: E402

ROW = {"scenario": "works_step", "outcome": "pass", "reasons": ["made up"], "run_id": "scn-20261227220000-aaaa"}


def missing(files) -> str:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "20261227-220000-ninth"
        for name in files:
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text("" if name.endswith(".log") else json.dumps(ROW), encoding="utf-8")
        out: list = []
        R.results(d, out)
        return "\n".join(out)


def test_files_nobody_asked_for():
    m = missing(["leaks/1-works_step.json", "window.log"])
    assert "not in the results folder" not in m, m


def test_the_old_games_are_told_as_before():
    m = missing(["dangers.json", "window.log"])
    assert all(f"{n}: not in the results folder" in m for n in ("walls.json", "hatch", "found.json")), m
    m = missing(["window.log"])                       # (stopped before its first result)
    assert "dangers.json: not in the results folder" in m, m
    m = missing(["leaks/1-works_step.json"])          # (its window's log is missed in any game)
    assert "window.log: not in the results folder" in m and "walls.json" not in m, m


if __name__ == "__main__":
    bad = good = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f()
                good += 1
                print("ok  ", k)
            except AssertionError as e:
                bad += 1
                print("FAIL", k, e)
    print(f"\n{good} passed, {bad} failed")
    sys.exit(1 if bad else 0)
