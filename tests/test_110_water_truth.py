"""(0.110 1.13) "Ready: a well" only when one gives water.  python tests/test_110_water_truth.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_well_truth import well_words, wells_giving  # noqa: E402


def state(gate):
    lid = {"project_id": 9, "gate": gate, "shaft_hatch": {"x": 1, "y": 2, "z": 3}}
    return {"buildings": {"other": {"Well": 1}}, "projects": {"open": [], "well_lids": [lid]}}


@test("a cavern well behind its shut hatch is no well; open, it is; switched off: any that stands")
def _():
    assert wells_giving(state("closed")) == 0 and well_words(state("closed"))[1] is False
    assert "1 shut against a danger" in well_words(state("closed"))[0]
    assert well_words(state("open")) == ("a well", True)
    PLANNER_CONFIG["water_well_truth_on"] = False
    try:
        assert well_words(state("closed")) == ("a well", True)
    finally:
        PLANNER_CONFIG["water_well_truth_on"] = True


if __name__ == "__main__":
    finish()
