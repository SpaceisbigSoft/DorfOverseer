"""(0.118, 7.3) The milestone of 7.3 measured: in each of the six fort types something of the fort's character changes at
least every two years of twelve, in a busy fort and in a poor one where nothing happens.

    python tests/test_118_sliders_years.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import character as C  # noqa: E402
import culture  # noqa: E402
import planner  # noqa: E402,F401
import preset_replay as PR  # noqa: E402
import quirks  # noqa: E402

Y = 403200


def date(t):
    return {"year": t // Y, "month_index": t % Y // 33600, "day": t % 33600 // 1200 + 1, "tick": t % Y}


def live(traits, i, busy, years=12):
    """{year: what changed}: culture's, the quirks' and the ages' own rules, asked once a month."""
    h = {"seed": f"Fort#1430.{5000 + i}~abc", "eras": [], "sieges": 0, "citizen_deaths": 0, "beasts_slain": [], "trades": 0}
    out: dict = {}
    for t in range(250 * Y, (250 + years) * Y, 28 * 1200):
        y, n = t // Y, t // Y - 250
        h["trades"], h["last_trade_year"] = n, y
        pop = min(110, 15 + 15 * n) if busy else min(60, 10 + 8 * n)
        f = {"fort_years": n, "citizens": pop, "births": n if busy else n // 3, "treasures": 5 * n if busy else n, "nobles": min(9, n + 2) if busy else 3}
        if busy:
            f.update(goblin_wars=1, library_years=max(0, n - 1), libraries=1, legendary=4 * n, marches=n // 2, moons=n // 2, children=n)
        s = {"date": date(t), "dwarves": {"total": pop}, "noble_demands": {"capital": False}, "nobles": [],
             "artifacts": {"artifacts": [{"mine": True, "id": k, "name": f"Work {k}"} for k in range(f["treasures"])]}}
        got = [culture.update_eras(h, culture.profile_from(traits, h), y), *quirks.update(h, traits, {}, date(t), f, goes_on=True, late=True), C.age(h, s, t)]
        if any(got):
            out.setdefault(y, []).extend(x for x in got if x)
    return out


@test("six types, twelve years, busy and poor: never more than two years without a change")
def _():
    for busy in (True, False):
        for i, (name, p) in enumerate(PR.presets().items()):
            got = live(p["traits"], i, busy)
            ys = sorted(got) + [262]
            assert max(b - a for a, b in zip(ys, ys[1:])) <= 2, (name, busy, got)


@test("and they differ: no two busy types live the same twelve years")
def _():
    said = {name: str(live(p["traits"], i, True)) for i, (name, p) in enumerate(PR.presets().items())}
    assert len(set(said.values())) == len(said) == 6


if __name__ == "__main__":
    raise SystemExit(finish())
