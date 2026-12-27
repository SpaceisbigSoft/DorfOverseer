"""(0.118c) tools/play_forward.py: a play of two years ends with its list of what failed, not with a ValueError."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import play_forward as P  # noqa: E402


def row(n):
    return {"parts": {"a": n}, "files": {}}


def test_short_plays_have_nothing_that_grows():
    for n in (0, 1, 2):
        assert P.grown([row(9000 * i) for i in range(n)]) == {}, n


def test_a_long_one_is_still_judged():
    assert P.grown([row(9000 * (i + 1)) for i in range(4)]) == {"a": (27000, 36000)}


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
    print("ok")
