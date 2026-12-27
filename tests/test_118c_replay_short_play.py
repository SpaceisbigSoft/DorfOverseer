"""(0.118c) tools/play_forward.py: a play of two years ends with its list of what failed, not with a ValueError."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / d) for d in ("tools", "tests")]
import play_forward as P  # noqa: E402
from harness import finish, test  # noqa: E402


def row(n):
    return {"parts": {"a": n}, "files": {}}


@test("a play of two years or less has nothing that grows")
def _():
    for n in (0, 1, 2):
        assert P.grown([row(9000 * i) for i in range(n)]) == {}, n


@test("a long one is still judged")
def _():
    assert P.grown([row(9000 * (i + 1)) for i in range(4)]) == {"a": (27000, 36000)}


if __name__ == "__main__":
    finish()
